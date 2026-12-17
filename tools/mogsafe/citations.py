"""
Capture ids behind a change, its citation file, its commit trailer and its MOGSAFE.md line.

Mogsafe rows link to captures in these ways, and all of them are collected:
- a column or tuple field named capture_id, first_capture or capture_ids (an array);
- a lens_url (https://lens.sruon.dev/c/<id>#packet=<n>) or download_url
  (https://mogsafe.sruon.dev/c/<id>), anywhere in a row;
- the gap tables' evidence array of named tuples, whose capture_id fields are found as
  above. Mogsafe keeps the newest 200 evidence entries per gap row, so for a gap row the
  ids are those 200 at most.
A column such as `captures` that counts captures holds no ids and is ignored.
"""

import datetime
import re
import subprocess
from pathlib import Path

from .common import REPO_ROOT, MogsafeError

ID_KEYS = {"capture_id", "capture_ids", "first_capture"}
CAPTURE_URL = re.compile(r"https://(?:lens|mogsafe)\.sruon\.dev/c/([A-Za-z0-9_-]+)")
CAPTURE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
CITATION_FILE = "citations.list"

# Up to this many ids go into the trailer and the MOGSAFE.md line themselves; more are
# cited by the committed citation file (the short form described in MOGSAFE.md).
INLINE_MAX = 20


def _collect(value, key, out):
    if isinstance(value, dict):
        for k, v in value.items():
            _collect(v, k, out)
    elif isinstance(value, list):
        for item in value:
            _collect(item, key, out)
    elif isinstance(value, str):
        if key in ID_KEYS:
            if not CAPTURE_ID.match(value):
                raise MogsafeError(f"{key} {value!r} is not a capture id")
            out.add(value)
        out.update(CAPTURE_URL.findall(value))


def row_capture_ids(columns, row):
    out = set()
    for column, value in zip(columns, row):
        _collect(value, column, out)
    return out


def snapshot_capture_ids(snapshot):
    """
    Every capture id in the snapshot's rows. Every row must carry at least one: a result
    is cited by the captures behind it, so a query that drops them is refused.
    """
    out = set()
    bare = 0
    for row in snapshot.rows:
        ids = row_capture_ids(snapshot.columns, row)
        bare += not ids
        out |= ids
    if bare:
        raise MogsafeError(
            f"snapshot {snapshot.query}: {bare} of {len(snapshot.rows)} rows carry no capture id. Select capture_id or "
            f"lens_url, an aggregate such as groupUniqArray(capture_id) AS capture_ids, or for a gap table "
            f"arrayDistinct(arrayMap(e -> e.capture_id, evidence)) AS capture_ids; or set cite = false for a lookup table"
        )
    return out


def change_capture_ids(change, queries=None):
    """{query name: ids} for the change's cited queries (or the named ones), from their snapshots."""
    names = queries or [q.name for q in change.queries.values() if q.cite]
    return {name: snapshot_capture_ids(change.load(name)) for name in names}


def citation_text(change, per_query):
    ids = sorted(set().union(*per_query.values())) if per_query else []
    lines = [
        f"# Mogsafe captures behind the change {change.name}: {len(ids)}.",
        "# Each is https://mogsafe.sruon.dev/c/<id>. Written by tools/mogsafe/cite.py; do not edit.",
    ]
    for name, found in per_query.items():
        snapshot = change.load(name)
        version = snapshot.mogsafe_version
        lines.append(
            f"# {name}: {len(snapshot.rows)} rows, {len(found)} captures, queried {snapshot.queried_at}, "
            f"archive {version['captures']} captures to release {version['latest_release']}"
        )
    lines.extend(ids)
    return "\n".join(lines) + "\n"


def write_citations(change, queries=None):
    """Write <change>/citations.list and return the sorted ids."""
    per_query = change_capture_ids(change, queries)
    (change.dir / CITATION_FILE).write_text(citation_text(change, per_query))
    return sorted(set().union(*per_query.values())) if per_query else []


def _ids_in(text):
    return [line for line in text.splitlines() if line and not line.startswith("#")]


def read_citations(change):
    """The ids in the change's citation file, after checking it still matches the snapshots."""
    path = change.dir / CITATION_FILE
    try:
        listed = _ids_in(path.read_text())
    except FileNotFoundError:
        raise MogsafeError(
            f"{path}: missing; run tools/mogsafe/cite.py citations {change.dir}"
        ) from None
    current = change_capture_ids(change)
    if listed != sorted(set().union(*current.values())):
        raise MogsafeError(
            f"{path}: out of date with the snapshots; run tools/mogsafe/cite.py citations {change.dir}"
        )
    return listed


def _repo_path(change, repo):
    try:
        return (change.dir / CITATION_FILE).relative_to(Path(repo).resolve()).as_posix()
    except ValueError:
        raise MogsafeError(
            f"{change.dir}: a change must be inside the repository {repo} to be cited"
        ) from None


def _cited(ids, short):
    if not ids:
        raise MogsafeError("no capture ids to cite")
    if len(ids) <= INLINE_MAX:
        return ", ".join(ids)
    return f"{len(ids)} captures, listed in {short}"


def trailer(change, repo=REPO_ROOT):
    """
    The Mogsafe-Captures: trailer for the commit that adds the change, from the citation
    file in the working tree, which that commit must include. The short form names the
    file "in this commit": later refreshes overwrite it, but the commit keeps its copy.
    """
    path = _repo_path(change, repo)
    return (
        f"Mogsafe-Captures: {_cited(read_citations(change), f'{path} in this commit')}"
    )


def message_with_trailer(message, line, repo=REPO_ROOT):
    """
    The commit message with the trailer line added to its last paragraph, beside
    Co-Authored-By and Claude-Session (git interpret-trailers, which replaces an earlier
    Mogsafe-Captures: trailer). Refused when the message holds a Mogsafe-Captures: line
    that git would not read as a trailer, or when git would not read the result's.
    """
    value = line.partition(": ")[2]
    result = _git_input(
        repo, message, "interpret-trailers", "--if-exists", "replace", "--trailer", line
    )
    parsed = _git_input(repo, result, "interpret-trailers", "--parse", "--unfold")
    read = [t for t in parsed.splitlines() if t.startswith("Mogsafe-Captures:")]
    written = [t for t in result.splitlines() if t.startswith("Mogsafe-Captures:")]
    if read != [f"Mogsafe-Captures: {value}"] or len(written) != 1:
        raise MogsafeError(
            f"the message holds a Mogsafe-Captures: line outside its last paragraph; "
            f"remove it ({TRAILER_PLACE})"
        )
    return result


def _git_input(repo, text, *args):
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            input=text, check=True, capture_output=True, text=True,
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise MogsafeError(f"git {args[0]}: {exc.stderr.strip()}") from exc


def _git(repo, *args):
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    except subprocess.CalledProcessError as exc:
        raise MogsafeError(f"git {args[0]}: {exc.stderr.strip()}") from exc


def commit_and_date(rev, repo=REPO_ROOT):
    """(full hash, author date YYYY-MM-DD) of a commit."""
    full = _git(
        repo, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}"
    ).strip()
    date = _git(repo, "log", "-1", "--format=%as", full).strip()
    return full, date


def changes_line(change, rev, what, repo=REPO_ROOT):
    """
    The MOGSAFE.md line for the commit `rev`, which added the change. The ids are read
    from the citation file as that commit has it, and the short form names the file at
    that commit, so a later refresh of the change does not alter what the line cites.
    """
    if "|" in what or "\n" in what:
        raise MogsafeError("the description may not hold | or a line break")
    full, date = commit_and_date(rev, repo)
    short = full[:10]
    trailers = _git(
        repo,
        "log",
        "-1",
        "--format=%(trailers:key=Mogsafe-Captures,valueonly)",
        full,
    ).strip()
    if not trailers:
        raise MogsafeError(
            f"commit {short} has no Mogsafe-Captures: trailer ({TRAILER_PLACE})"
        )
    path = _repo_path(change, repo)
    ids = _ids_in(_git(repo, "show", f"{full}:{path}"))
    return f"- {short} | {date} | {_cited(ids, f'{path} at {short}')} | {what}"


NONE_YET = "None yet. No change in this repository has used Mogsafe data."
CHANGES_HEADING = "## Changes"
CHANGES_LINE = re.compile(
    r"- (?P<commit>[0-9a-f]{10}) \| (?P<date>\d{4}-\d{2}-\d{2}) \| (?P<cited>[^|]+) \| (?P<what>[^|]+)"
)
SHORT_FORM = re.compile(
    r"(?P<count>\d+) captures, listed in (?P<path>\S+) at (?P<at>[0-9a-f]{10})"
)
INLINE_IDS = re.compile(r"[A-Za-z0-9_-]+(?:, [A-Za-z0-9_-]+)*")


# Published commits whose Mogsafe-Captures: line git does not read as a trailer. Each
# message is already on the fork, so it cannot be corrected; its ids are still in the message.
# No other commit is excused: a new commit with the same mistake is refused.
NOT_A_GIT_TRAILER = {
    "5cbffe9b452287f553194d97ae6f4d68f770306d": "its Mogsafe-Captures: line is in its own "
    "paragraph above the Co-Authored-By / Claude-Session block, so git does not read it as "
    "a trailer; the commit is already published",
    "710edde347e1f82f07b59c4054e526067329b0b4": "its Mogsafe-Captures: line is in its own "
    "paragraph above the Co-Authored-By / Claude-Session block, so git does not read it as "
    "a trailer; the commit is already published",
    "1ac0beca2b772304ffde651cc07f6a1ba0791fc8": "its Mogsafe-Captures: line is in its own "
    "paragraph above the Co-Authored-By / Claude-Session block, so git does not read it as "
    "a trailer; the commit is already published",
}
TRAILER_PLACE = (
    "the Mogsafe-Captures: line must be in the message's last paragraph, with "
    "Co-Authored-By and Claude-Session and no blank line between them"
)


def _line_problems(n, line):
    """Problems of one Changes list line (n is its line number in the file), against changes_line's format."""
    match = CHANGES_LINE.fullmatch(line)
    if not match:
        return None, [
            f"line {n}: not a Changes line in the format "
            f"'- <commit> | <YYYY-MM-DD> | <captures> | <what>': {line!r}"
        ]
    problems = []
    commit, cited = match["commit"], match["cited"]
    try:
        datetime.date.fromisoformat(match["date"])
    except ValueError:
        problems.append(f"line {n}: {match['date']} is not a date")
    short = SHORT_FORM.fullmatch(cited)
    if short:
        if short["at"] != commit:
            problems.append(
                f"line {n}: the citation file is named at {short['at']}, not at the line's commit {commit}"
            )
        if int(short["count"]) <= INLINE_MAX:
            problems.append(
                f"line {n}: {short['count']} captures are written inline, not in the short form"
            )
    elif INLINE_IDS.fullmatch(cited):
        if len(cited.split(", ")) > INLINE_MAX:
            problems.append(
                f"line {n}: more than {INLINE_MAX} ids inline; use the short form"
            )
    else:
        problems.append(
            f"line {n}: the captures are neither comma-separated ids nor "
            f"'<N> captures, listed in <path> at <commit>': {cited!r}"
        )
    return match, problems


def _commit_problems(listed, repo):
    """
    Problems of the listed commits {abbreviated hash: (line number, author date on the
    line)}: each must be a commit in the repository with a Mogsafe-Captures: trailer, and
    the line's date its author date. Read-only: git cat-file and git log.
    """
    if not listed:
        return []
    names = list(listed)
    found = _git_input(
        repo, "".join(f"{name}^{{commit}}\n" for name in names), "cat-file", "--batch-check"
    ).splitlines()
    problems = []
    full = {}
    for name, answer in zip(names, found):
        n = listed[name][0]
        fields = answer.split()
        if len(fields) == 3 and fields[1] == "commit":
            full[fields[0]] = name
        elif answer.endswith(" ambiguous"):
            problems.append(f"line {n}: {name} names more than one object in the repository")
        else:
            problems.append(f"line {n}: commit {name} is not in the repository")
    if full:
        log = _git(
            repo,
            "log",
            "--no-walk=unsorted",
            "--format=%H %as %(trailers:key=Mogsafe-Captures,valueonly,unfold,separator=%x2C )",
            "--end-of-options",
            *full,
        )
        for entry in log.splitlines():
            commit, date, trailers = (entry.split(" ", 2) + [""])[:3]
            name = full[commit]
            n, line_date = listed[name]
            if not trailers.strip() and commit not in NOT_A_GIT_TRAILER:
                problems.append(
                    f"line {n}: commit {name} has no Mogsafe-Captures: trailer ({TRAILER_PLACE})"
                )
            if date != line_date:
                problems.append(
                    f"line {n}: dated {line_date}, but commit {name} was authored {date}"
                )
    return problems


def mogsafe_md_problems(text, repo=REPO_ROOT):
    """
    Everything wrong with MOGSAFE.md's text that a merge can leave behind (MOGSAFE.md
    merges by union, which keeps both sides of a conflict), as a list of messages; empty
    when it is whole:
    - one '## Changes' heading;
    - below it NONE_YET alone, or list lines only, each in changes_line's format;
    - no commit listed twice, and dates that do not increase down the list;
    - every listed commit in the repository with a Mogsafe-Captures: trailer, dated on
      its line with its author date;
    - no paragraph repeated in the text above the list.
    """
    lines = text.splitlines()
    headings = [n for n, line in enumerate(lines, 1) if line == CHANGES_HEADING]
    if len(headings) != 1:
        where = ", ".join(str(n) for n in headings)
        return [f"{len(headings)} '{CHANGES_HEADING}' headings (lines {where or 'none'}); there must be one"]
    start = headings[0]
    problems = []

    head = "\n".join(lines[: start - 1])
    seen = {}
    for paragraph in re.split(r"\n[ \t]*\n", head):
        paragraph = paragraph.strip("\n")
        if not paragraph.strip():
            continue
        if paragraph in seen:
            first = paragraph.splitlines()[0]
            problems.append(f"the paragraph starting {first!r} appears twice above the list")
        seen[paragraph] = True

    body = [(n, line) for n, line in enumerate(lines[start:], start + 1) if line.strip()]
    if [line for _, line in body] == [NONE_YET]:
        return problems
    listed = {}
    previous = None
    for n, line in body:
        match, line_problems = _line_problems(n, line)
        problems += line_problems
        if not match:
            continue
        commit, date = match["commit"], match["date"]
        if commit in listed:
            problems.append(f"line {n}: commit {commit} is listed twice (first on line {listed[commit][0]})")
            continue
        listed[commit] = (n, date)
        if previous and date > previous[1]:
            problems.append(
                f"line {n}: dated {date}, after line {previous[0]}'s {previous[1]}; the list is newest first"
            )
        previous = (n, date)
    return problems + _commit_problems(listed, repo)


def check_mogsafe_md(text, repo=REPO_ROOT, what="MOGSAFE.md"):
    problems = mogsafe_md_problems(text, repo)
    if problems:
        raise MogsafeError(f"{what} is damaged; repair it by hand first:\n  " + "\n  ".join(problems))


def add_changes_line(mogsafe_md_text, line, repo=REPO_ROOT):
    """
    MOGSAFE.md's text with the line added at the top of its Changes list (newest first).
    Refused when the text already fails mogsafe_md_problems, or would after the line is added.
    """
    check_mogsafe_md(mogsafe_md_text, repo)
    head, sep, rest = mogsafe_md_text.partition(f"\n{CHANGES_HEADING}\n")
    if not sep:
        raise MogsafeError(f"MOGSAFE.md has no '{CHANGES_HEADING}' section")
    body = rest.lstrip("\n")
    commit = line.split(" | ", 1)[0]
    if commit in {existing.split(" | ", 1)[0] for existing in body.splitlines()}:
        raise MogsafeError(f"MOGSAFE.md already lists {commit[2:]}")
    if body.startswith(NONE_YET):
        body = body[len(NONE_YET) :].lstrip("\n")
    body = line + "\n" + body
    added = head + sep + "\n" + body.rstrip("\n") + "\n"
    check_mogsafe_md(added, repo, f"MOGSAFE.md with the line {line!r} added")
    return added

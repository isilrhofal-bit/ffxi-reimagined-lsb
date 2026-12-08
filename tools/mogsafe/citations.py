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
        raise MogsafeError(f"commit {short} has no Mogsafe-Captures: trailer")
    path = _repo_path(change, repo)
    ids = _ids_in(_git(repo, "show", f"{full}:{path}"))
    return f"- {short} | {date} | {_cited(ids, f'{path} at {short}')} | {what}"


NONE_YET = "None yet. No change in this repository has used Mogsafe data."


def add_changes_line(mogsafe_md_text, line):
    """MOGSAFE.md's text with the line added at the top of its Changes list (newest first)."""
    head, sep, rest = mogsafe_md_text.partition("\n## Changes\n")
    if not sep:
        raise MogsafeError("MOGSAFE.md has no '## Changes' section")
    body = rest.lstrip("\n")
    commit = line.split(" | ", 1)[0]
    if commit in {existing.split(" | ", 1)[0] for existing in body.splitlines()}:
        raise MogsafeError(f"MOGSAFE.md already lists {commit[2:]}")
    if body.startswith(NONE_YET):
        body = body[len(NONE_YET) :].lstrip("\n")
    body = line + "\n" + body
    return head + sep + "\n" + body.rstrip("\n") + "\n"

#!/usr/bin/env python3
"""
Offline tests for tools/mogsafe. Run: python3 -I tools/mogsafe/test_mogsafe.py

No network and no database. The real-file tests read data/zones/*/mobs.yaml and sql/*.sql
and write only to temporary directories (the citation tests make a throwaway git
repository there). When pyyaml is installed, edited mobs.yaml text is parsed and compared;
when ruamel.yaml is installed too (tools/requirements.txt), it also goes through
tools/yaml/format.py's own format_text, which is what `format.py --check` compares.
"""

import datetime
import difflib
import glob
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))

from tools.mogsafe import citations  # noqa: E402
from tools.mogsafe.common import REPO_ROOT, TOOLS_DIR, MogsafeError, Raw  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml, align  # noqa: E402
from tools.mogsafe.snapshot import (  # noqa: E402
    STATE_COLUMNS,
    ROW_COLUMN,
    Change,
    Snapshot,
    parse_tool_result,
)
from tools.mogsafe.sql_rows import (  # noqa: E402
    MultiRowInsertError,
    SqlFile,
    decode,
    encode,
)

FIXTURES = HERE / "fixtures"
EXAMPLE = HERE / "example"

try:
    import yaml as pyyaml

    YamlLoader = getattr(pyyaml, "CSafeLoader", pyyaml.SafeLoader)
except ImportError:
    pyyaml = None

format_text = None
if importlib.util.find_spec("ruamel") and pyyaml:
    os.environ["LSB_FORMAT_YAML_REEXEC"] = "1"  # never re-exec the test process
    spec = importlib.util.spec_from_file_location(
        "lsb_yaml_format", REPO_ROOT / "tools" / "yaml" / "format.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    format_text = module.format_text


def fixture(name):
    return (FIXTURES / name).read_text()


def changed_lines(before, after):
    """
    The removed and added lines of a minimal line diff, ignoring context.

    autojunk is off: with it on, difflib ignores any line that makes up more than 1 % of a
    file of 200 lines or more, so it cannot anchor on those lines and reports unchanged ones
    as changed. Yahse Hunting Grounds ends in Reive entries whose lines ("attributes:",
    "mob_mods:", "no_drops: 1", "no_kill_reward: 1") repeat that often, and a one-line edit
    of its last spawn showed as five changed lines.
    """
    matcher = difflib.SequenceMatcher(
        None, before.splitlines(), after.splitlines(), autojunk=False
    )
    lines = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != "equal":
            lines += ["-" + line for line in matcher.a[i1:i2]]
            lines += ["+" + line for line in matcher.b[j1:j2]]
    return lines


def make_change(tmp, queries):
    Path(tmp, "queries.toml").write_text(queries)
    return Change(tmp)


# The queries the recorded fixtures wrapped_lens.json and wrapped_empty.json were run for.
REAL = (
    "[queries.lens]\n"
    'sql = "SELECT capture_id, lens_url FROM weather ORDER BY capture_id LIMIT 2"\n'
    "[queries.none]\n"
    'sql = "SELECT capture_id, lens_url FROM weather WHERE 0"\n'
)
SIMPLE = '[queries.lens]\nsql = "SELECT capture_id FROM weather ORDER BY capture_id"\n'
PAGED = '[queries.p]\nsql = "SELECT capture_id FROM captures ORDER BY capture_id"\npage_size = 2\n'
VERSION = {
    "captures": 9174,
    "last_capture_ms": 1796723207925,
    "latest_release": "30261102_1",
}


def wrapped(change, name, page, ids, captures=9174, query_hash=None):
    """A query tool result in the shape the wrapped SQL returns (see the recorded fixtures)."""
    state = [
        query_hash or change.query(name).page_hash(page),
        captures,
        VERSION["last_capture_ms"],
        VERSION["latest_release"],
    ]
    rows = [state + [i, n + 1] for n, i in enumerate(ids)] or [state + [None, None]]
    return {
        "columns": STATE_COLUMNS + ["capture_id", ROW_COLUMN],
        "rows": rows,
        "truncated": False,
    }


def git(repo, *args):
    return subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "-c",
            "user.name=test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


class ToolOutput(unittest.TestCase):
    def test_wrapper_and_inner(self):
        outer = parse_tool_result(fixture("wrapped_lens.json"))
        self.assertEqual(outer["columns"][:4], STATE_COLUMNS)
        self.assertEqual(len(outer["rows"]), 2)
        self.assertEqual(parse_tool_result(json.dumps(outer)), outer)

    def test_tool_error_is_refused(self):
        with self.assertRaisesRegex(
            MogsafeError, "returned an error.*UNKNOWN_IDENTIFIER"
        ):
            parse_tool_result(fixture("error.out"))

    def test_malformed_outputs_are_refused(self):
        for text in [
            "[1, 2]",
            '{"result": 5}',
            '{"result": "{\\"columns\\": [\\"a\\"], \\"rows\\": [1]}"}',
            '{"columns": ["a"], "rows": [[1, 2]]}',
            "{",
        ]:
            with self.assertRaises(MogsafeError, msg=text):
                parse_tool_result(text)


class Snapshots(unittest.TestCase):
    def test_real_result_round_trip(self):
        """Recorded output of the wrapped SQL: state columns removed, rows kept in order."""
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, REAL)
            saved = change.save_result(
                "lens",
                parse_tool_result(fixture("wrapped_lens.json")),
                now="2026-12-08T10:00:00Z",
            )
            text = change.snapshot_path("lens").read_text()
            self.assertIn(
                '\n    ["--_MbwXaYjON", "https://lens.sruon.dev/c/--_MbwXaYjON#packet=315"],\n',
                text,
            )
            loaded = change.load("lens")
            self.assertEqual(loaded, saved)
            self.assertEqual(loaded.to_json(), text)
            self.assertEqual(loaded.columns, ["capture_id", "lens_url"])
            self.assertEqual(loaded.mogsafe_version, VERSION)
            self.assertEqual(loaded.pages[0]["mogsafe_version"], VERSION)
            self.assertEqual(loaded.records()[1]["capture_id"], "-04Yk5jYXQH1")

    def test_real_empty_result_keeps_its_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, REAL)
            snapshot = change.save_result(
                "none", parse_tool_result(fixture("wrapped_empty.json"))
            )
            self.assertEqual(snapshot.rows, [])
            self.assertEqual(snapshot.mogsafe_version, VERSION)

    def test_result_of_other_sql_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, REAL)
            with self.assertRaisesRegex(MogsafeError, "not from the SQL refresh.py"):
                change.save_result(
                    "none", parse_tool_result(fixture("wrapped_lens.json"))
                )
            change = make_change(tmp, SIMPLE)
            with self.assertRaisesRegex(MogsafeError, "no archive state columns"):
                change.save_result("lens", {"columns": ["capture_id"], "rows": [["a"]]})
            self.assertFalse(change.snapshot_path("lens").exists())

    def test_missing_unreadable_and_changed_sql_are_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE)
            self.assertEqual(change.status()[0][1], "missing")
            with self.assertRaisesRegex(MogsafeError, "missing"):
                change.load("lens")
            change.save_result("lens", wrapped(change, "lens", 0, ["a"]))
            change = make_change(tmp, SIMPLE.replace("ORDER BY", "WHERE 1 ORDER BY"))
            self.assertEqual(change.status()[0][1], "the SQL in queries.toml changed")
            with self.assertRaisesRegex(MogsafeError, "SQL in queries.toml changed"):
                change.load("lens")
            data = json.loads(change.snapshot_path("lens").read_text())
            del data["rows"]
            change.snapshot_path("lens").write_text(json.dumps(data))
            self.assertIn("no 'rows' key", change.status()[0][1])
            with self.assertRaisesRegex(MogsafeError, "no 'rows' key"):
                change.load("lens")

    def test_age(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE + "max_age_days = 30\n")
            change.save_result(
                "lens", wrapped(change, "lens", 0, ["a"]), now="2026-01-01T00:00:00Z"
            )
            later = datetime.datetime(2026, 1, 20, tzinfo=datetime.UTC)
            much_later = datetime.datetime(2026, 3, 1, tzinfo=datetime.UTC)
            self.assertIsNone(change.status(later)[0][1])
            self.assertEqual(
                change.status(much_later)[0][1], "59 days old, max_age_days is 30"
            )
            change.load("lens")  # a generator may still use an old snapshot

    def test_truncated_result_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE)
            with self.assertRaisesRegex(MogsafeError, "set page_size"):
                change.save_result("lens", parse_tool_result(fixture("truncated.json")))
            self.assertFalse(change.snapshot_path("lens").exists())

    def test_paging_records_each_pages_own_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, PAGED)
            query = change.query("p")
            self.assertTrue(
                query.page_sql(1).endswith("ORDER BY capture_id\nLIMIT 2 OFFSET 2")
            )
            self.assertIn("LIMIT 2 OFFSET 2\n)) AS __q", query.run_sql(1))
            change.save_result("p", wrapped(change, "p", 0, ["a", "b"]))
            self.assertEqual(change.status()[0][1:], ("incomplete, next page 1", 1))
            self.assertIn(query.page_hash(1), change.refresh_plan())
            with self.assertRaisesRegex(MogsafeError, "incomplete"):
                change.load("p")
            with self.assertRaisesRegex(MogsafeError, "for page 1"):
                change.save_result("p", wrapped(change, "p", 2, ["c"]))
            with self.assertRaisesRegex(MogsafeError, "3 rows for a page of 2"):
                change.save_result("p", wrapped(change, "p", 1, ["c", "d", "e"]))
            change.save_result("p", wrapped(change, "p", 1, ["c", "d"]))
            self.assertFalse(change.read_snapshot("p").version_changed_between_pages)
            # a capture arrives before the last page is read
            snapshot = change.save_result(
                "p", wrapped(change, "p", 2, ["e"], captures=9175)
            )
            self.assertTrue(snapshot.complete)
            self.assertTrue(snapshot.version_changed_between_pages)
            loaded = change.load("p")
            self.assertEqual([r[0] for r in loaded.rows], ["a", "b", "c", "d", "e"])
            self.assertEqual([p["rows"] for p in loaded.pages], [2, 2, 1])
            self.assertEqual(
                [p["mogsafe_version"]["captures"] for p in loaded.pages],
                [9174, 9174, 9175],
            )
            self.assertEqual(loaded.mogsafe_version["captures"], 9174)

    def test_page_zero_restarts_paging(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, PAGED)
            change.save_result("p", wrapped(change, "p", 0, ["a", "b"]))
            change.save_result("p", wrapped(change, "p", 1, ["c", "d"]))
            snapshot = change.save_result("p", wrapped(change, "p", 0, ["x", "y"]))
            self.assertEqual(snapshot.rows, [["x"], ["y"]])
            self.assertEqual(len(snapshot.pages), 1)

    def test_full_last_page_needs_an_empty_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, PAGED)
            change.save_result("p", wrapped(change, "p", 0, ["a", "b"]))
            self.assertFalse(
                change.save_result("p", wrapped(change, "p", 1, ["c", "d"])).complete
            )
            empty = change.save_result("p", wrapped(change, "p", 2, []))
            self.assertTrue(empty.complete)
            self.assertEqual(len(empty.rows), 4)

    def test_paged_query_needs_an_outer_order_by_and_no_limit(self):
        refused = {
            "SELECT a FROM t": "ORDER BY",
            "SELECT a FROM (SELECT a FROM t ORDER BY a)": "ORDER BY",
            "SELECT a, 'ORDER BY' FROM t": "ORDER BY",
            "SELECT a FROM t -- ORDER BY a": "ORDER BY",
            "SELECT a FROM t ORDER BY a LIMIT 10": "LIMIT or OFFSET",
            "SELECT a FROM t ORDER BY a LIMIT 5, 10;": "LIMIT or OFFSET",
            "SELECT a FROM t ORDER BY a\nOFFSET 3 ROWS": "LIMIT or OFFSET",
        }
        accepted = [
            "SELECT a FROM t order\n  by a",
            "SELECT a FROM t ORDER BY a LIMIT 1 BY b",
            "SELECT a FROM (SELECT a FROM t LIMIT 10) ORDER BY a",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for sql, message in refused.items():
                with self.assertRaisesRegex(MogsafeError, message, msg=sql):
                    make_change(
                        tmp, f"[queries.p]\nsql = {json.dumps(sql)}\npage_size = 2\n"
                    )
            for sql in accepted:
                make_change(
                    tmp, f"[queries.p]\nsql = {json.dumps(sql)}\npage_size = 2\n"
                )

    def test_query_file_types_are_checked(self):
        cases = {
            'sql = "SELECT 1 ORDER BY 1"\npage_size = "5"': "page_size must be int",
            'sql = "SELECT 1 ORDER BY 1"\npage_size = true': "page_size must be int",
            'sql = "SELECT 1"\nmax_age_days = 1.5': "max_age_days must be int",
            'sql = "SELECT 1"\ncite = "no"': "cite must be bool",
            "sql = 5": "sql must be str",
            'sql = "SELECT 1"\nextra = 1': "needs sql",
        }
        with tempfile.TemporaryDirectory() as tmp:
            for body, message in cases.items():
                with self.assertRaisesRegex(MogsafeError, message, msg=body):
                    make_change(tmp, f"[queries.p]\n{body}\n")
            with self.assertRaisesRegex(MogsafeError, "must be a table"):
                make_change(tmp, "[queries]\np = 1\n")
            with self.assertRaisesRegex(MogsafeError, "queries go under"):
                make_change(tmp, "queries = 1\n")

    def test_save_snapshot_cli(self):
        """The CLI as an agent runs it: tool output on stdin, or from the file Claude Code saved."""
        script = HERE / "save_snapshot.py"
        with tempfile.TemporaryDirectory() as tmp:
            make_change(tmp, REAL)
            run = subprocess.run(
                [sys.executable, "-I", str(script), tmp, "lens"],
                input=fixture("wrapped_lens.json"),
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("2 rows, complete", run.stdout)
            run = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(script),
                    tmp,
                    "none",
                    "--input",
                    str(FIXTURES / "wrapped_empty.json"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            for args in (
                ["--input", str(FIXTURES / "error.out")],
                ["--input", str(Path(tmp) / "no such file")],
            ):
                run = subprocess.run(
                    [sys.executable, "-I", str(script), tmp, "lens", *args],
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(run.returncode, 1, args)
                self.assertTrue(run.stderr.startswith("error: "), run.stderr)
                self.assertNotIn("Traceback", run.stderr)

    def test_refresh_cli(self):
        script = HERE / "refresh.py"
        with tempfile.TemporaryDirectory() as tmp:
            make_change(tmp, SIMPLE)
            run = subprocess.run(
                [sys.executable, "-I", str(script), tmp],
                capture_output=True,
                text=True,
                cwd=REPO_ROOT / "data",
            )
            self.assertEqual(run.returncode, 3)
            self.assertIn("== lens: missing", run.stdout)
            self.assertIn("count() AS mogsafe_captures", run.stdout)
            # both paths absolute, whatever the working directory
            save = HERE / "save_snapshot.py"
            self.assertIn(f"python3 -I {save} {Path(tmp).resolve()} lens", run.stdout)


class Citations(unittest.TestCase):
    def test_ids_from_every_kind_of_link(self):
        gap = parse_tool_result(fixture("gap_rows.json"))
        self.assertEqual(
            citations.row_capture_ids(gap["columns"], gap["rows"][0]), {"Mj7goJPb_Bs_"}
        )
        columns = ["first_capture", "lens_url", "download_url", "captures", "note"]
        row = [
            "AAAAAAAAAAAA",
            "https://lens.sruon.dev/c/BBBBBBBBBBBB#packet=1",
            "https://mogsafe.sruon.dev/c/CCCCCCCCCCCC",
            42,
            "seen in https://lens.sruon.dev/c/D-D_DDDDDDDD#packet=9",
        ]
        self.assertEqual(
            citations.row_capture_ids(columns, row),
            {"AAAAAAAAAAAA", "BBBBBBBBBBBB", "CCCCCCCCCCCC", "D-D_DDDDDDDD"},
        )
        # the evidence tuple alone, without a capture_ids column
        self.assertEqual(
            citations.row_capture_ids(["ev"], [gap["rows"][0][1]]), {"Mj7goJPb_Bs_"}
        )

    def test_rows_without_ids_are_refused(self):
        snapshot = Snapshot(
            "q",
            "",
            "",
            "",
            VERSION,
            ["capture_id", "n"],
            [["AAAAAAAAAAAA", 1], [None, 2]],
        )
        with self.assertRaisesRegex(MogsafeError, "1 of 2 rows carry no capture id"):
            citations.snapshot_capture_ids(snapshot)

    def test_bad_id_is_refused(self):
        with self.assertRaisesRegex(MogsafeError, "not a capture id"):
            citations.row_capture_ids(["capture_id"], ["a b"])

    def test_example_change_made_through_the_mcp_tool(self):
        """The committed example: snapshots saved from real Mogsafe output, paged, and cited."""
        change = Change(EXAMPLE)
        self.assertTrue(all(problem is None for _, problem, _ in change.status()))
        oldest = change.load("oldest_captures")
        self.assertEqual([p["rows"] for p in oldest.pages], [3, 2])
        self.assertEqual(
            oldest.columns, ["capture_id", "release", "start_ms", "download_url"]
        )
        expected = [
            "6A5dsBT_Ypl8",
            "l7ZLGh2uG6kc",
            "q15Q868JOZVU",
            "v89ucP0rT0Vi",
            "y9dSbdTiueoi",
        ]
        self.assertEqual(
            [row[0] for row in oldest.rows], [expected[i] for i in (2, 1, 4, 3, 0)]
        )
        self.assertEqual(
            citations.change_capture_ids(change), {"oldest_captures": set(expected)}
        )
        self.assertEqual(citations.read_citations(change), expected)
        per_query = citations.change_capture_ids(change)
        self.assertEqual(
            (EXAMPLE / "citations.list").read_text(),
            citations.citation_text(change, per_query),
        )
        self.assertEqual(
            citations.trailer(change), "Mogsafe-Captures: " + ", ".join(expected)
        )
        self.assertEqual(
            change.load("weather_names").records()[6], {"id": 6, "name": "Rain"}
        )

    def test_citation_is_pinned_to_its_commit(self):
        """A refresh after the commit changes the working file, not what the commit cites."""
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            Path(repo, "levels").mkdir()
            change = make_change(Path(repo, "levels"), SIMPLE)
            ids = [f"id{n:09d}x" for n in range(citations.INLINE_MAX + 1)]
            change.save_result("lens", wrapped(change, "lens", 0, ids))
            with self.assertRaisesRegex(MogsafeError, "missing"):
                citations.trailer(change, repo)
            self.assertEqual(len(citations.write_citations(change)), 21)
            trailer = citations.trailer(change, repo)
            self.assertEqual(
                trailer,
                "Mogsafe-Captures: 21 captures, listed in levels/citations.list in this commit",
            )
            git(repo, "add", "-A")
            git(repo, "commit", "-q", "-m", f"Mob levels\n\n{trailer}")
            head = git(repo, "rev-parse", "HEAD").strip()

            # refreshed and re-cited after the commit, not committed
            change.save_result("lens", wrapped(change, "lens", 0, ids[:3]))
            citations.write_citations(change)
            line = citations.changes_line(change, "HEAD", "Mob levels", repo)
            date = git(repo, "log", "-1", "--format=%as").strip()
            self.assertEqual(
                line,
                f"- {head[:10]} | {date} | 21 captures, listed in "
                f"levels/citations.list at {head[:10]} | Mob levels",
            )
            self.assertEqual(
                citations.trailer(change, repo),
                "Mogsafe-Captures: " + ", ".join(ids[:3]),
            )

            git(repo, "commit", "-q", "--allow-empty", "-m", "no trailer")
            with self.assertRaisesRegex(MogsafeError, "no Mogsafe-Captures: trailer"):
                citations.changes_line(change, "HEAD", "x", repo)
            for rev in ("--all", "-h", "nosuchrev"):
                with self.assertRaises(MogsafeError, msg=rev):
                    citations.changes_line(change, rev, "x", repo)
            with self.assertRaises(MogsafeError):
                citations.changes_line(change, head, "a | b", repo)


REAL_HEAD = (REPO_ROOT / "MOGSAFE.md").read_text().partition("\n## Changes\n")[0]


def cited_commits(repo, dates, trailer=True):
    """Commits in a throwaway repository, one per date, each with a Mogsafe-Captures: trailer."""
    out = []
    for n, date in enumerate(dates):
        message = f"change {n}"
        if trailer:
            message += "\n\nMogsafe-Captures: AAAAAAAAAAAA"
        git(repo, "commit", "-q", "--allow-empty", f"--date={date}T12:00:00", "-m", message)
        out.append(git(repo, "rev-parse", "HEAD").strip()[:10])
    return out


def changes_md(lines):
    """MOGSAFE.md: the real head, and the given Changes lines (or None yet)."""
    return f"{REAL_HEAD}\n## Changes\n\n" + ("\n".join(lines) or citations.NONE_YET) + "\n"


class MogsafeMd(unittest.TestCase):
    """
    MOGSAFE.md merges by union (.gitattributes), which keeps both sides of a conflict.
    mogsafe_md_problems finds what that leaves behind; add_changes_line refuses to write
    onto such a file. git is used read-only on the real repository, and to make commits
    only in throwaway repositories.
    """

    def test_real_mogsafe_md_is_whole(self):
        # every problem, each naming its line, in the failure message
        self.assertEqual(
            citations.mogsafe_md_problems((REPO_ROOT / "MOGSAFE.md").read_text()), []
        )

    def test_real_mogsafe_md_top_line_written_again(self):
        """add_changes_line on the real file without its top line gives the real file back."""
        real = (REPO_ROOT / "MOGSAFE.md").read_text()
        head, sep, rest = real.partition("\n## Changes\n")
        top, _, others = rest.lstrip("\n").partition("\n")
        self.assertTrue(top.startswith("- "), top)
        without = head + sep + "\n" + (others or citations.NONE_YET + "\n")
        self.assertEqual(citations.add_changes_line(without, top), real)

    def lines(self, repo, dates, what="change"):
        return [
            f"- {commit} | {date} | AAAAAAAAAAAA | {what} {date}"
            for commit, date in zip(cited_commits(repo, dates), dates)
        ][::-1]

    def merge_union(self, tmp, ours, base, theirs):
        """ours merged with theirs by `git merge-file --union`, as git merges MOGSAFE.md."""
        for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
            Path(tmp, name).write_text(text)
        subprocess.run(
            ["git", "-C", tmp, "merge-file", "--union", "ours", "base", "theirs"],
            check=True,
            capture_output=True,
        )
        return Path(tmp, "ours").read_text()

    def test_add_changes_line(self):
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            old, new = self.lines(repo, ["2026-12-08", "2026-12-09"])[::-1]
            first = citations.add_changes_line(changes_md([]), old, repo)
            self.assertEqual(first, changes_md([old]))
            second = citations.add_changes_line(first, new, repo)
            self.assertEqual(second, changes_md([new, old]))
            with self.assertRaisesRegex(MogsafeError, "already lists"):
                citations.add_changes_line(second, old.replace("change", "again"), repo)
            # an older commit's line may not go above a newer one
            with self.assertRaisesRegex(MogsafeError, "newest first"):
                citations.add_changes_line(first.replace(old, new), old, repo)
            # nor a line whose commit has no trailer, or is not in the repository
            (bare,) = cited_commits(repo, ["2026-12-10"], trailer=False)
            line = f"- {bare} | 2026-12-10 | AAAAAAAAAAAA | bare"
            with self.assertRaisesRegex(MogsafeError, "no Mogsafe-Captures: trailer"):
                citations.add_changes_line(second, line, repo)
            with self.assertRaisesRegex(MogsafeError, "not in the repository"):
                citations.add_changes_line(second, line.replace(bare, "f" * 10), repo)
            # onto a damaged file: refused before anything is added
            damaged = changes_md([new, new, old])
            with self.assertRaisesRegex(MogsafeError, "(?s)MOGSAFE.md is damaged.*listed twice"):
                citations.add_changes_line(damaged, "- x", repo)

    def test_trailer_outside_the_last_paragraph(self):
        """
        The excused published commits really have the mistake; a new commit with it is refused,
        and the same commit with the line in the last paragraph is accepted.
        """
        for commit in citations.NOT_A_GIT_TRAILER:
            message = git(REPO_ROOT, "log", "-1", "--format=%B", commit)
            self.assertIn("\nMogsafe-Captures: ", message, commit)
            self.assertEqual(
                git(REPO_ROOT, "log", "-1", "--format=%(trailers:key=Mogsafe-Captures)", commit).strip(),
                "",
                commit,
            )
        attribution = "Co-Authored-By: A <a@example.invalid>\nClaude-Session: https://example.invalid/s"
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            commits = {}
            for name, message in [
                ("wrong", f"wrong\n\nBody.\n\nMogsafe-Captures: AAAAAAAAAAAA\n\n{attribution}\n"),
                (
                    "right",
                    citations.message_with_trailer(
                        f"right\n\nBody.\n\n{attribution}\n", "Mogsafe-Captures: AAAAAAAAAAAA", repo
                    ),
                ),
            ]:
                git(repo, "commit", "-q", "--allow-empty", "--date=2026-12-08T12:00:00", "-m", message)
                commits[name] = git(repo, "rev-parse", "HEAD").strip()[:10]
            self.assertEqual(
                git(repo, "log", "-1", "--format=%B"),
                f"right\n\nBody.\n\n{attribution}\nMogsafe-Captures: AAAAAAAAAAAA\n\n",
            )
            wrong = f"- {commits['wrong']} | 2026-12-08 | AAAAAAAAAAAA | wrong"
            md = changes_md([f"- {commits['right']} | 2026-12-08 | AAAAAAAAAAAA | right", wrong])
            self.assertEqual(
                citations.mogsafe_md_problems(md, repo),
                [
                    f"line {md.splitlines().index(wrong) + 1}: commit {commits['wrong']} has no "
                    f"Mogsafe-Captures: trailer ({citations.TRAILER_PLACE})"
                ],
            )
            # message_with_trailer refuses a draft that already holds the line in the wrong place,
            # and replaces a trailer that is in the right place
            with self.assertRaisesRegex(MogsafeError, "outside its last paragraph"):
                citations.message_with_trailer(
                    f"x\n\nMogsafe-Captures: B\n\n{attribution}\n", "Mogsafe-Captures: C", repo
                )
            again = citations.message_with_trailer(
                f"x\n\n{attribution}\nMogsafe-Captures: B\n", "Mogsafe-Captures: C", repo
            )
            self.assertEqual(again, f"x\n\n{attribution}\nMogsafe-Captures: C\n")

    def test_union_keeps_a_corrected_line_and_its_original(self):
        """One branch corrects the top line, another adds its own line above it."""
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            new, mid, old = self.lines(repo, ["2026-12-08", "2026-12-09", "2026-12-10"])
            corrected = mid.replace("change", "corrected")
            base = changes_md([mid, old])
            ours = changes_md([corrected, old])
            theirs = changes_md([new, mid, old])
            for whole in (base, ours, theirs):
                self.assertEqual(citations.mogsafe_md_problems(whole, repo), [])
            merged = self.merge_union(repo, ours, base, theirs)
            self.assertIn(corrected, merged)
            self.assertIn(f"\n{mid}\n", merged)
            problems = citations.mogsafe_md_problems(merged, repo)
            self.assertIn(f"commit {mid[2:12]} is listed twice", "\n".join(problems))

    def test_union_brings_a_deleted_line_back(self):
        """
        One branch replaces the top line, whose commit was rebased away, with the rebased
        commit's line; another adds its own line above the old one.
        """
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            new, rebased, old = self.lines(repo, ["2026-12-08", "2026-12-09", "2026-12-10"])
            gone = rebased.replace(rebased[2:12], "f" * 10)
            ours = changes_md([rebased, old])
            self.assertEqual(citations.mogsafe_md_problems(ours, repo), [])
            merged = self.merge_union(
                repo, ours, changes_md([gone, old]), changes_md([new, gone, old])
            )
            self.assertIn(gone, merged)
            problems = "\n".join(citations.mogsafe_md_problems(merged, repo))
            self.assertIn(f"commit {'f' * 10} is not in the repository", problems)

    def test_union_repeats_a_paragraph(self):
        """Both branches add the same paragraph to the head, each between two of its own."""
        with tempfile.TemporaryDirectory() as tmp:
            one = "Same paragraph."
            base = changes_md([])
            anchor = "\n## Format\n"
            def plus(*paragraphs):
                return base.replace(anchor, "\n" + "\n\n".join(paragraphs) + "\n" + anchor)
            ours = plus("First branch.", one, "First branch ends.")
            theirs = plus("Second branch.", one, "Second branch ends.")
            for whole in (ours, theirs):
                self.assertEqual(citations.mogsafe_md_problems(whole, tmp), [])
            merged = self.merge_union(tmp, ours, base, theirs)
            self.assertEqual(merged.count(one), 2)
            self.assertEqual(
                citations.mogsafe_md_problems(merged, tmp),
                ["the paragraph starting 'Same paragraph.' appears twice above the list"],
            )

    def test_malformed_lists(self):
        with tempfile.TemporaryDirectory() as repo:
            git(repo, "init", "-q")
            (line,) = self.lines(repo, ["2026-12-08"])
            commit = line[2:12]
            problems = citations.mogsafe_md_problems
            self.assertRegex(
                problems(changes_md([line]) + "\n## Changes\n", repo)[0], "2 '## Changes' headings"
            )
            self.assertRegex(problems(REAL_HEAD, repo)[0], "0 '## Changes' headings")
            for bad, message in [
                (line + " | more", "not a Changes line"),
                ("some text", "not a Changes line"),
                (citations.NONE_YET, "not a Changes line"),
                (line.replace("2026-12-08", "2026-12-07"), "authored 2026-12-08"),
                (line.replace("2026-12-08", "2026-13-08"), "not a date"),
                (line.replace("AAAAAAAAAAAA", "a b"), "neither comma-separated"),
                (
                    line.replace("AAAAAAAAAAAA", ", ".join(["AAAAAAAAAAAA"] * 21)),
                    "more than 20 ids inline",
                ),
                (
                    line.replace("AAAAAAAAAAAA", f"21 captures, listed in x/citations.list at {'f' * 10}"),
                    f"named at {'f' * 10}",
                ),
                (
                    line.replace("AAAAAAAAAAAA", f"20 captures, listed in x/citations.list at {commit}"),
                    "written inline",
                ),
            ]:
                # NONE_YET is allowed only as the list's only line
                lines = [line, bad] if bad == citations.NONE_YET else [bad]
                found = "\n".join(problems(changes_md(lines), repo))
                self.assertIn(message, found, bad)
            short = line.replace("AAAAAAAAAAAA", f"21 captures, listed in x/citations.list at {commit}")
            self.assertEqual(problems(changes_md([short]), repo), [])


MOBS = """\
templates:

  Crab:
    id:      5
    species: crab # a comment
    attributes:
      combat:
        delay: 240
      spawn:
        respawn: 300
    loot:
      drops:
        - chance: common
          item:   crab_shell

spawns:
  100: # the first
    template: Crab
    level:    [1, 2]
  101:
    template: Crab
    level:    [3, 4]
"""


class MobsYamlEdits(unittest.TestCase):
    def check_format(self, text):
        self.assertEqual(align(text), text)
        if format_text:
            self.assertEqual(format_text(text), text)

    def test_changed_lines_with_repeated_lines(self):
        """A one-line edit before 300 repeated lines (over 1 % of the file) is one pair."""
        before = "head: 1\n" + "  x: 1\n" * 300
        after = "head: 2\n" + "  x: 1\n" * 300
        self.assertEqual(changed_lines(before, after), ["-head: 1", "+head: 2"])
        before = "".join(f"line {n}\n" for n in range(300)) + "head: 1\n" + "  x: 1\n" * 10
        after = before.replace("head: 1", "head: 2")
        self.assertEqual(changed_lines(before, after), ["-head: 1", "+head: 2"])

    def test_set_existing_keeps_comment_and_realigns(self):
        doc = MobsYaml(MOBS)
        self.assertTrue(doc.set("Crab", ["species"], "giant_crab"))
        self.assertEqual(
            changed_lines(MOBS, doc.text()),
            [
                "-    species: crab # a comment",
                "+    species: giant_crab # a comment",
            ],
        )
        self.check_format(doc.text())

    def test_set_spawn_by_id(self):
        doc = MobsYaml(MOBS)
        doc.set(101, ["level"], [5, 6])
        self.assertEqual(
            changed_lines(MOBS, doc.text()),
            ["-    level:    [3, 4]", "+    level:    [5, 6]"],
        )
        self.assertEqual(doc.get("100", ["level"]), "[1, 2]")
        self.assertFalse(doc.set(100, ["level"], [1, 2]))

    def test_insert_missing_keys(self):
        doc = MobsYaml(MOBS)
        doc.set(100, ["attributes", "spawn", "respawn"], 180)
        doc.set("Crab", ["attributes", "combat", "skill"], "scythe")
        self.assertEqual(
            changed_lines(MOBS, doc.text()),
            [
                "+        skill: scythe",
                "+    attributes:",
                "+      spawn:",
                "+        respawn: 180",
            ],
        )
        text = doc.text()
        self.assertIn(
            "      combat:\n        delay: 240\n        skill: scythe\n      spawn:\n",
            text,
        )
        self.assertIn(
            "    level:    [1, 2]\n    attributes:\n      spawn:\n        respawn: 180\n  101:\n",
            text,
        )
        self.check_format(text)
        if pyyaml:
            data = pyyaml.safe_load(text)
            self.assertEqual(
                data["spawns"][100]["attributes"], {"spawn": {"respawn": 180}}
            )

    def test_delete(self):
        doc = MobsYaml(MOBS)
        self.assertTrue(doc.delete("Crab", ["attributes", "spawn"]))
        self.assertNotIn("respawn", doc.text())
        self.assertFalse(doc.delete("Crab", ["attributes", "spawn"]))
        self.check_format(doc.text())
        # the last key of a mapping takes its emptied parents with it
        self.assertTrue(doc.delete("Crab", ["attributes", "combat", "delay"]))
        self.assertNotIn("attributes", doc.text())
        self.assertIn("    species: crab # a comment\n    loot:\n", doc.text())
        self.check_format(doc.text())

    def test_refusals(self):
        doc = MobsYaml(MOBS)
        with self.assertRaisesRegex(MogsafeError, "no mob Lobster"):
            doc.set("Lobster", ["level"], 1)
        with self.assertRaisesRegex(MogsafeError, "holds a block"):
            doc.set("Crab", ["attributes"], 1)
        with self.assertRaisesRegex(MogsafeError, "Raw"):
            doc.set("Crab", ["species"], {"a": 1})

    def test_paths_through_a_value_are_refused(self):
        """species holds a value, so species.x has nowhere to go: no edit, no invalid YAML."""
        doc = MobsYaml(MOBS)
        for call in (
            lambda: doc.set("Crab", ["species", "x"], 1),
            lambda: doc.set("Crab", ["attributes", "combat", "delay", "x", "y"], 1),
            lambda: doc.get("Crab", ["species", "x"]),
            lambda: doc.delete("Crab", ["species", "x"]),
            lambda: doc.set(100, ["level", "x"], 1),
        ):
            with self.assertRaisesRegex(MogsafeError, "holds the value"):
                call()
        self.assertEqual(doc.text(), MOBS)
        # a key holding nothing (null) may still become a mapping
        doc = MobsYaml(
            MOBS.replace("      spawn:\n        respawn: 300\n", "      spawn:\n")
        )
        doc.set("Crab", ["attributes", "spawn", "respawn"], 60)
        if pyyaml:
            self.assertEqual(
                pyyaml.safe_load(doc.text())["templates"]["Crab"]["attributes"][
                    "spawn"
                ],
                {"respawn": 60},
            )

    def test_value_rendering(self):
        doc = MobsYaml(MOBS)
        doc.set("Crab", ["species"], "yes")
        self.assertIn("species: 'yes'", doc.text())
        doc.set("Crab", ["species"], Raw("[a, b]"))
        self.assertIn("species: [a, b]", doc.text())


class MobsYamlRealFiles(unittest.TestCase):
    FILES = sorted(glob.glob(str(REPO_ROOT / "data" / "zones" / "*" / "mobs.yaml")))

    def test_every_file_is_formatter_stable_before_editing(self):
        self.assertGreater(len(self.FILES), 200)
        for path in self.FILES:
            text = Path(path).read_text()
            self.assertEqual(align(text), text, path)

    def test_level_edit_in_every_file(self):
        """
        Change the first and last spawn's level, and add a respawn to the last, in every
        file: only those lines differ, the file stays formatted, and it parses to the
        original data with exactly those values changed.
        """
        edited = 0
        for path in self.FILES:
            text = Path(path).read_text()
            doc = MobsYaml(text, path)
            spawns, _ = doc._children(doc._children(-1)[0]["spawns"])
            with_level = [mob for mob in spawns if doc.get(mob, ["level"]) is not None]
            if not with_level:
                continue  # every level set by Lua
            edited += 1
            before = pyyaml.load(text, YamlLoader) if pyyaml else None
            last = with_level[-1]
            doc.set(last, ["attributes", "spawn", "respawn"], 77)
            if pyyaml:
                after = pyyaml.load(doc.text(), YamlLoader)
                spawn = after["spawns"][int(last)]
                self.assertEqual(spawn["attributes"]["spawn"].pop("respawn"), 77, path)
                for key in ("spawn", "attributes"):
                    holder = spawn["attributes"] if key == "spawn" else spawn
                    if not holder[key]:
                        del holder[key]
                self.assertEqual(after, before, path)
            self.assertTrue(doc.delete(last, ["attributes", "spawn", "respawn"]))
            self.assertEqual(doc.text(), text, f"{path}: respawn added and removed")
            for mob in with_level[:1] + with_level[-1:]:
                old = doc.get(mob, ["level"])
                new = [1, 1] if old != "[1, 1]" else [2, 2]
                doc.set(mob, ["level"], new)
                self.assertEqual(
                    len(changed_lines(text, doc.text())), 2, f"{path} {mob}"
                )
                self.assertEqual(align(doc.text()), doc.text(), path)
                if pyyaml:
                    after = pyyaml.load(doc.text(), YamlLoader)
                    self.assertEqual(after["spawns"][int(mob)]["level"], new, path)
                    after["spawns"][int(mob)]["level"] = before["spawns"][int(mob)][
                        "level"
                    ]
                    self.assertEqual(after, before, path)
                doc.set(mob, ["level"], Raw(old))
                self.assertEqual(doc.text(), text, f"{path} {mob}: set and set back")
        self.assertGreater(edited, 200)

    def test_bibiki_bay_edits(self):
        # A copy of data/zones/bibiki_bay/mobs.yaml as upstream LSB had it, so the
        # expected diff stays the same when mob data changes edit the real file.
        path = TOOLS_DIR / "fixtures" / "bibiki_bay_mobs.yaml"
        text = path.read_text()
        doc = MobsYaml.from_file(path)
        doc.set(16793619, ["level"], [36, 39])  # research example: Coastal Opo-opo 36
        doc.set("Coastal_Opo-opo", ["attributes", "spawn", "respawn"], 180)
        doc.set(
            "Apsaras", ["attributes", "spawn", "respawn"], 1200
        )  # insert beside type, realigns it
        doc.set(
            16793618, ["attributes", "combat", "delay"], 200
        )  # new block under a spawn
        diff = changed_lines(text, doc.text())
        self.assertEqual(
            diff,
            [
                "-        type: [scripted]",
                "+        type:    [scripted]",
                "+        respawn: 1200",
                "-        respawn: 300",
                "+        respawn: 180",
                "+    attributes:",
                "+      combat:",
                "+        delay: 200",
                "-    level:    [37, 39]",
                "+    level:    [36, 39]",
            ],
        )
        edited = doc.text()
        self.assertEqual(align(edited), edited)
        if format_text:
            self.assertEqual(format_text(edited), edited)
        if pyyaml:
            before, after = pyyaml.safe_load(text), pyyaml.safe_load(edited)
            self.assertEqual(after["spawns"][16793619]["level"], [36, 39])
            self.assertEqual(
                after["templates"]["Apsaras"]["attributes"]["spawn"],
                {"type": ["scripted"], "respawn": 1200},
            )
            after["spawns"][16793619]["level"] = [37, 39]
            after["templates"]["Coastal_Opo-opo"]["attributes"]["spawn"][
                "respawn"
            ] = 300
            del after["templates"]["Apsaras"]["attributes"]["spawn"]["respawn"]
            del after["spawns"][16793618]["attributes"]
            self.assertEqual(after, before)
            self.assertEqual(list(after["templates"]), list(before["templates"]))


SQL = """\
CREATE TABLE `t` (
  `id` smallint(5) unsigned NOT NULL,
  `name` varchar(30) DEFAULT NULL,
  `x` float(7,3) NOT NULL,
  `blob` binary(4) DEFAULT NULL,
  PRIMARY KEY (`id`)
);

-- group A
INSERT INTO `t` VALUES (1,'Crab',1.500,0x0A0B);   -- one
INSERT INTO `t` VALUES(2,'O\\'Brien, Jr. (x); y',-2.000,NULL);
INSERT INTO `t` VALUE (3,'it''s',0.000,NULL); # hash comment
INSERT INTO `t` VALUES (6,@NAME,1 + 2 * (3),@FLAG_A | @FLAG_B);
INSERT INTO `m` VALUES (1,2),(3,4);
INSERT INTO `c` VALUES (1,
  2);
INSERT INTO `c2` VALUES (1,'two'
);
"""


class SqlEdits(unittest.TestCase):
    def test_read(self):
        sql = SqlFile.from_text(SQL)
        rows = sql.rows("t")
        self.assertEqual(
            [r.values for r in rows][:2],
            [[1, "Crab", 1.5, "0x0A0B"], [2, "O'Brien, Jr. (x); y", -2.0, None]],
        )
        self.assertEqual(rows[2]["name"], "it's")
        self.assertEqual(
            rows[3].values, [6, "@NAME", "1 + 2 * (3)", "@FLAG_A | @FLAG_B"]
        )
        self.assertIsInstance(rows[3]["blob"], Raw)
        self.assertEqual(sql.text(), SQL)

    def test_set_keeps_formatting(self):
        sql = SqlFile.from_text(SQL)
        row = sql.find_one("t", id=1)
        self.assertTrue(sql.set(row, "x", 12.25))
        self.assertTrue(sql.set(row, "name", "Big Crab"))
        self.assertFalse(sql.set(row, "id", 1))
        self.assertFalse(sql.set(sql.find_one("t", id=3), "x", 0.0))
        self.assertEqual(
            changed_lines(SQL, sql.text()),
            [
                "-INSERT INTO `t` VALUES (1,'Crab',1.500,0x0A0B);   -- one",
                "+INSERT INTO `t` VALUES (1,'Big Crab',12.250,0x0A0B);   -- one",
            ],
        )
        sql.set(sql.find_one("t", id=2), "name", "a'b\\c")
        self.assertEqual(sql.find_one("t", id=2)["name"], "a'b\\c")
        self.assertIn("(2,'a\\'b\\\\c',-2.000,NULL);\n", sql.text())

    def test_insert_and_delete(self):
        sql = SqlFile.from_text(SQL)
        first = sql.find_one("t", id=1)
        sql.insert(
            "t",
            {"id": 4, "name": None, "x": Raw("4.000"), "blob": None},
            after=first,
            comment="four",
        )
        sql.insert("t", [5, "Five", Raw("5.000"), None])
        sql.delete(sql.find_one("t", id=2))
        self.assertEqual(
            changed_lines(SQL, sql.text()),
            [
                "-INSERT INTO `t` VALUES(2,'O\\'Brien, Jr. (x); y',-2.000,NULL);",
                "+INSERT INTO `t` VALUES (4,NULL,4.000,NULL);  -- four",
                "+INSERT INTO `t` VALUES (5,'Five',5.000,NULL);",
            ],
        )
        with self.assertRaisesRegex(MogsafeError, "columns"):
            sql.insert("t", {"id": 6})

    def test_index(self):
        sql = SqlFile.from_text(SQL)
        index = sql.index("t", "name")
        self.assertEqual([row["id"] for row in index[("Crab",)]], [1])
        self.assertEqual(len(index), 4)

    def test_multi_row_insert_is_refused(self):
        sql = SqlFile.from_text(SQL)
        with self.assertRaisesRegex(
            MultiRowInsertError, "multi-row or multi-line INSERT"
        ):
            sql.rows("m")
        with self.assertRaises(MultiRowInsertError):
            sql.find("m", id=1)

    def test_row_continued_on_next_line_refuses_only_its_table(self):
        sql = SqlFile.from_text(SQL)
        for table in ("c", "c2"):
            with self.assertRaisesRegex(MultiRowInsertError, f"`{table}`"):
                sql.rows(table)
        row = sql.find_one("t", id=1)
        sql.set(row, "id", 7)
        self.assertEqual(len(changed_lines(SQL, sql.text())), 2)

    def test_values_read_back_exactly(self):
        cases = [
            (0.25, "0.5", "0.25"),
            (172.2504, "172.250", "172.2504"),
            (12.25, "1.500", "12.250"),
            (2.0, "5", "2"),
            (3.0, "1.000", "3.000"),
            (1e-7, "0.5", "0.0000001"),
            (0.1, None, "0.1"),
            (123456789012345678, "0", "123456789012345678"),
            (-0.5, "1.00", "-0.50"),
        ]
        for value, old, expected in cases:
            self.assertEqual(encode(value, old), expected, (value, old))
            self.assertEqual(decode(encode(value, old)), value, (value, old))
        for value in [
            "it's",
            "a\\b",
            "line\nbreak",
            "nul\0",
            "cr\r",
            "ctrl-z\x1a",
            "tab\tq",
            "''",
            "NULL",
        ]:
            literal = encode(value)
            self.assertNotIn("\n", literal)
            self.assertEqual(decode(literal), value, repr(value))
        self.assertEqual(encode(None), "NULL")
        self.assertIsNone(decode(encode(None)))
        for bad in (float("nan"), float("inf")):
            with self.assertRaises(MogsafeError):
                encode(bad, "1.0")

    def test_set_float_that_needs_more_decimals(self):
        sql = SqlFile.from_text(SQL)
        row = sql.find_one("t", id=1)
        self.assertTrue(sql.set(row, "x", 1.5004))
        self.assertEqual(sql.find_one("t", id=1)["x"], 1.5004)
        self.assertFalse(sql.set(row, "x", 1.5004))


class SqlRealFiles(unittest.TestCase):
    FILES = sorted(glob.glob(str(REPO_ROOT / "sql" / "*.sql")))

    def test_every_file_reads_and_writes_back_unchanged(self):
        refused = set()
        rows = 0
        for path in self.FILES:
            sql = SqlFile.from_file(path)
            self.assertEqual(sql.text(), Path(path).read_text(), path)
            refused |= set(sql.refused)
            rows += sum(1 for item in sql.items if not isinstance(item, str))
        self.assertEqual(refused, {"cheat_types", "unity_system"})
        self.assertGreater(rows, 100000)

    def test_real_edits_touch_one_line(self):
        cases = [
            (
                "despoil_effects.sql",
                "despoil_effects",
                {"itemId": 644},
                "effectId",
                146,
            ),
            (
                "fishing_area.sql",
                "fishing_area",
                {"zoneid": 2, "areaid": 1},
                "center_x",
                1.5,
            ),
            ("mob_pools.sql", "mob_pools", {"poolid": 1}, "cmbDelay", 200),
            (
                "mob_spell_lists.sql",
                "mob_spell_lists",
                {"spell_list_id": 1, "spell_id": 389},
                "max_level",
                99,
            ),
            (
                "mob_skill_lists.sql",
                "mob_skill_lists",
                {"skill_list_id": 2, "mob_skill_id": 804},
                "skill_list_name",
                "Turtle",
            ),
        ]
        for name, table, where, column, value in cases:
            path = REPO_ROOT / "sql" / name
            text = path.read_text()
            sql = SqlFile.from_file(path)
            row = sql.find_one(table, **where)
            old = row.raw[row._index(column)]
            self.assertTrue(sql.set(row, column, value), name)
            diff = changed_lines(text, sql.text())
            self.assertEqual(len(diff), 2, name)
            self.assertEqual(
                diff[0][1:].replace(old, "@", 1),
                diff[1][1:].replace(row.raw[row._index(column)], "@", 1),
                name,
            )
            sql.set(row, column, Raw(old))
            self.assertEqual(sql.text(), text, name)
        fishing = SqlFile.from_file(REPO_ROOT / "sql" / "fishing_area.sql").find_one(
            "fishing_area", zoneid=2, areaid=1
        )
        self.assertEqual(fishing["center_x"], 172.25)


if __name__ == "__main__":
    unittest.main(verbosity=1)

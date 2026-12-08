#!/usr/bin/env python3
"""
Offline tests for tools/mogsafe. Run: python3 -I tools/mogsafe/test_mogsafe.py

No network and no database. The real-file tests read data/zones/*/mobs.yaml and sql/*.sql
and write only to temporary directories. When ruamel.yaml and pyyaml are installed
(tools/requirements.txt), edited mobs.yaml files are also run through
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
from tools.mogsafe.common import REPO_ROOT, MogsafeError, Raw  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml, align  # noqa: E402
from tools.mogsafe.snapshot import (
    Change,
    Snapshot,
    parse_tool_result,
    parse_version,
)  # noqa: E402
from tools.mogsafe.sql_rows import MultiRowInsertError, SqlFile  # noqa: E402

FIXTURES = HERE / "fixtures"
EXAMPLE = HERE / "example"

try:
    import yaml as pyyaml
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
    """The (old, new) line pairs a diff shows, ignoring context."""
    diff = list(
        difflib.unified_diff(before.splitlines(), after.splitlines(), n=0, lineterm="")
    )
    return [line for line in diff[2:] if not line.startswith("@@")]


def make_change(tmp, queries):
    Path(tmp, "queries.toml").write_text(queries)
    return Change(tmp)


SIMPLE = '[queries.lens]\nsql = "SELECT capture_id, lens_url FROM weather LIMIT 2"\n'
PAGED = '[queries.p]\nsql = "SELECT capture_id FROM captures ORDER BY capture_id"\npage_size = 2\n'
VERSION = {
    "captures": 9174,
    "last_capture_ms": 1796723207925,
    "latest_release": "30261102_1",
}


def result(ids):
    return {"columns": ["capture_id"], "rows": [[i] for i in ids], "truncated": False}


class ToolOutput(unittest.TestCase):
    def test_wrapper_and_inner(self):
        wrapped = parse_tool_result(fixture("lens_rows.json"))
        self.assertEqual(wrapped["columns"], ["capture_id", "lens_url"])
        self.assertEqual(len(wrapped["rows"]), 2)
        self.assertEqual(parse_tool_result(json.dumps(wrapped)), wrapped)

    def test_tool_error_is_refused(self):
        with self.assertRaisesRegex(
            MogsafeError, "returned an error.*UNKNOWN_IDENTIFIER"
        ):
            parse_tool_result(fixture("error.out"))

    def test_not_a_query_result(self):
        with self.assertRaisesRegex(MogsafeError, "no columns and rows"):
            parse_tool_result(fixture("versions.json"))

    def test_version_from_versions_tool(self):
        self.assertEqual(
            parse_version(fixture("versions.json")),
            {
                "captures": 5763 + 52 + 264,
                "last_capture_ms": 1796714209455,
                "latest_release": "30261102_1",
            },
        )

    def test_version_from_query(self):
        self.assertEqual(parse_version(fixture("version_query.json")), VERSION)

    def test_version_from_other_result_is_refused(self):
        with self.assertRaises(MogsafeError):
            parse_version(fixture("lens_rows.json"))


class Snapshots(unittest.TestCase):
    def test_save_load_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE)
            saved = change.save_result(
                "lens",
                parse_tool_result(fixture("lens_rows.json")),
                VERSION,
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
            self.assertEqual(
                loaded.sql, "SELECT capture_id, lens_url FROM weather LIMIT 2"
            )
            self.assertEqual(loaded.mogsafe_version, VERSION)
            self.assertEqual(loaded.queried_at, "2026-12-08T10:00:00Z")
            self.assertEqual(loaded.records()[1]["capture_id"], "-04Yk5jYXQH1")

    def test_empty_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE)
            change.save_result("lens", result([]), VERSION)
            self.assertEqual(change.load("lens").rows, [])

    def test_missing_and_changed_sql_are_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE)
            self.assertEqual(change.status()[0][1], "missing")
            with self.assertRaisesRegex(MogsafeError, "missing"):
                change.load("lens")
            change.save_result(
                "lens", parse_tool_result(fixture("lens_rows.json")), VERSION
            )
            change = make_change(tmp, SIMPLE.replace("LIMIT 2", "LIMIT 3"))
            self.assertEqual(change.status()[0][1], "the SQL in queries.toml changed")
            with self.assertRaisesRegex(MogsafeError, "SQL in queries.toml changed"):
                change.load("lens")

    def test_age(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, SIMPLE + "max_age_days = 30\n")
            change.save_result(
                "lens", result(["aaaaaaaaaaaa"]), VERSION, now="2026-01-01T00:00:00Z"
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
                change.save_result(
                    "lens", parse_tool_result(fixture("truncated.json")), VERSION
                )
            self.assertFalse(change.snapshot_path("lens").exists())

    def test_paging(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, PAGED)
            query = change.query("p")
            self.assertTrue(
                query.page_sql(1).endswith("ORDER BY capture_id\nLIMIT 2 OFFSET 2")
            )
            change.save_result("p", result(["a", "b"]), VERSION)
            self.assertEqual(change.status()[0][1:], ("incomplete, next page 1", 1))
            self.assertIn("LIMIT 2 OFFSET 2", change.refresh_plan())
            with self.assertRaisesRegex(MogsafeError, "incomplete"):
                change.load("p")
            with self.assertRaisesRegex(MogsafeError, "next page to save is 1"):
                change.save_result("p", result(["c"]), VERSION, page=2)
            with self.assertRaisesRegex(MogsafeError, "3 rows for a page of 2"):
                change.save_result("p", result(["c", "d", "e"]), VERSION, page=1)
            change.save_result("p", result(["c", "d"]), VERSION, page=1)
            newer = dict(VERSION, captures=9175)
            snapshot = change.save_result("p", result(["e"]), newer, page=2)
            self.assertTrue(snapshot.complete)
            self.assertTrue(snapshot.version_changed_between_pages)
            loaded = change.load("p")
            self.assertEqual([r[0] for r in loaded.rows], ["a", "b", "c", "d", "e"])
            self.assertEqual([p["rows"] for p in loaded.pages], [2, 2, 1])
            self.assertEqual(loaded.mogsafe_version, VERSION)

    def test_full_last_page_needs_an_empty_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            change = make_change(tmp, PAGED)
            change.save_result("p", result(["a", "b"]), VERSION)
            self.assertFalse(
                change.save_result("p", result(["c", "d"]), VERSION, page=1).complete
            )
            self.assertTrue(
                change.save_result("p", result([]), VERSION, page=2).complete
            )

    def test_paged_query_needs_order_by(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(MogsafeError, "ORDER BY"):
                make_change(tmp, PAGED.replace(" ORDER BY capture_id", ""))

    def test_save_snapshot_cli(self):
        """The CLI as an agent runs it: tool output on stdin, or from the file Claude Code saved."""
        with tempfile.TemporaryDirectory() as tmp:
            make_change(tmp, SIMPLE)
            script = HERE / "save_snapshot.py"
            version = fixture("version_query.json")
            run = subprocess.run(
                [sys.executable, "-I", str(script), tmp, "lens", "--version", version],
                input=fixture("lens_rows.json"),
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
                    "lens",
                    "--input",
                    str(FIXTURES / "lens_rows.json"),
                    "--version",
                    str(FIXTURES / "versions.json"),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(Change(tmp).load("lens").mogsafe_version["captures"], 6079)
            run = subprocess.run(
                [
                    sys.executable,
                    "-I",
                    str(script),
                    tmp,
                    "lens",
                    "--input",
                    str(FIXTURES / "error.out"),
                    "--version",
                    version,
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(run.returncode, 1)
            self.assertIn("error: ", run.stderr)

    def test_refresh_cli_exit_status(self):
        script = HERE / "refresh.py"
        with tempfile.TemporaryDirectory() as tmp:
            make_change(tmp, SIMPLE)
            run = subprocess.run(
                [sys.executable, "-I", str(script), tmp], capture_output=True, text=True
            )
            self.assertEqual(run.returncode, 3)
            self.assertIn("== lens: missing", run.stdout)
            self.assertIn("SELECT count() AS captures", run.stdout)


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
        self.assertEqual(len(oldest.pages), 2)
        self.assertEqual([p["rows"] for p in oldest.pages], [3, 2])
        expected = [
            "6A5dsBT_Ypl8",
            "l7ZLGh2uG6kc",
            "q15Q868JOZVU",
            "v89ucP0rT0Vi",
            "y9dSbdTiueoi",
        ]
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

    def test_trailer_short_form_and_changes_line(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            change = make_change(tmp, SIMPLE)
            ids = [f"id{n:09d}x" for n in range(citations.INLINE_MAX + 1)]
            change.save_result("lens", result(ids), VERSION)
            with self.assertRaisesRegex(MogsafeError, "missing"):
                citations.trailer(change)
            self.assertEqual(len(citations.write_citations(change)), 21)
            rel = Path(tmp).relative_to(REPO_ROOT).as_posix()
            short = f"21 captures, listed in {rel}/citations.list"
            self.assertEqual(citations.trailer(change), f"Mogsafe-Captures: {short}")
            line = citations.changes_line(
                change, "0123456789", "2026-12-08", "Mob levels from retail"
            )
            self.assertEqual(
                line, f"- 0123456789 | 2026-12-08 | {short} | Mob levels from retail"
            )
            with self.assertRaises(MogsafeError):
                citations.changes_line(change, "0123456789", "2026-12-08", "a | b")
            change.save_result(
                "lens", result(ids[:3]), VERSION
            )  # refreshed, not re-cited
            with self.assertRaisesRegex(MogsafeError, "out of date"):
                citations.trailer(change)

    def test_add_changes_line_to_real_mogsafe_md(self):
        text = (REPO_ROOT / "MOGSAFE.md").read_text()
        first = citations.add_changes_line(
            text, "- aaaaaaaaaa | 2026-12-08 | X | first"
        )
        self.assertNotIn(citations.NONE_YET, first)
        self.assertTrue(
            first.endswith("## Changes\n\n- aaaaaaaaaa | 2026-12-08 | X | first\n")
        )
        second = citations.add_changes_line(
            first, "- bbbbbbbbbb | 2026-12-09 | Y | second"
        )
        self.assertTrue(
            second.endswith(
                "\n- bbbbbbbbbb | 2026-12-09 | Y | second\n- aaaaaaaaaa | 2026-12-08 | X | first\n"
            )
        )
        self.assertEqual(second.split("## Changes")[0], text.split("## Changes")[0])
        with self.assertRaisesRegex(MogsafeError, "already lists"):
            citations.add_changes_line(second, "- aaaaaaaaaa | 2026-12-08 | X | again")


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
        """Change the first and last spawn's level in every file: one line differs, the file stays formatted."""
        for path in self.FILES:
            text = Path(path).read_text()
            doc = MobsYaml(text, path)
            spawns, _ = doc._children(doc._children(-1)[0]["spawns"])
            with_level = [mob for mob in spawns if doc.get(mob, ["level"]) is not None]
            for mob in with_level[:1] + with_level[-1:]:
                old = doc.get(mob, ["level"])
                doc.set(mob, ["level"], [1, 1] if old != "[1, 1]" else [2, 2])
                self.assertEqual(
                    len(changed_lines(text, doc.text())), 2, f"{path} {mob}"
                )
                self.assertEqual(align(doc.text()), doc.text(), path)
                doc.set(mob, ["level"], Raw(old))
                self.assertEqual(
                    doc.text(),
                    text,
                    f"{path} {mob}: set and set back is not the original",
                )

    def test_bibiki_bay_edits(self):
        path = REPO_ROOT / "data" / "zones" / "bibiki_bay" / "mobs.yaml"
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

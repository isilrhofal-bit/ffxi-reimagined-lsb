#!/usr/bin/env python3
"""
Checks the result.info value 4 that LSB's scripts send on weapon skills and damaging job
abilities (action category 3) against every such retail result by a player or trust:
snapshots/category3.json, 605 groups of action, message and miss from 9,256 captures.

In retail, value 4 depends on the action alone, not on the outcome: every result of
Spirit Jump (260), Soul Jump (293) and Last Stand (221) carries it, hits and misses alike, and
no result of any other category-3 action does. The client reads result.info as the routines'
work value 0x2B, and the routines of animations 204 (Jump, Spirit Jump), 209 (High Jump,
Soul Jump) and 241 (Last Stand) switch on value 4 there.

result_info.lua runs the real scripts of Jump, High Jump, Spirit Jump, Soul Jump and
Last Stand under luajit, without server or database, for a hit and for a miss.

    python3 -I tools/mogsafe/changes/info_bit4_1217/test_info_bit4.py
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

VALUE = 4
JUMP, HIGH_JUMP, SPIRIT_JUMP, SOUL_JUMP, LAST_STAND = 66, 67, 260, 293, 221
SCRIPTED = {JUMP, HIGH_JUMP, SPIRIT_JUMP, SOUL_JUMP, LAST_STAND}

# result.miss: 0 hit, 1 miss, 2 guarded, 4 blocked; only 1 is an outcome without damage.
MISS = 1


def retail_groups():
    snapshot = json.loads((HERE / "snapshots" / "category3.json").read_text())
    columns = snapshot["columns"]
    return [dict(zip(columns, row)) for row in snapshot["rows"]]


def lsb_info():
    """{(action id, "hit" or "miss"): info} from result_info.lua."""
    luajit = shutil.which("luajit")
    if luajit is None:
        raise unittest.SkipTest("luajit is not installed")

    output = subprocess.run(
        [luajit, str(HERE / "result_info.lua")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout

    found = {}
    for line in output.splitlines():
        action_id, outcome, info = line.split("\t")
        found[(int(action_id), outcome)] = int(info)
    return found


class RetailValue4(unittest.TestCase):
    def test_retail_sets_it_by_action_alone(self):
        """Each group is all or nothing, and the actions with value 4 are exactly these three."""
        with_value = set()
        for group in retail_groups():
            self.assertIn(group["with_4"], (0, group["results"]), group["lens_url"])
            if group["with_4"]:
                with_value.add(group["action_id"])

        self.assertEqual(with_value, {SPIRIT_JUMP, SOUL_JUMP, LAST_STAND})

        by_action = {}
        for group in retail_groups():
            by_action.setdefault(group["action_id"], set()).add(bool(group["with_4"]))
        for action_id in with_value:
            self.assertEqual(by_action[action_id], {True}, action_id)

    def test_scripts_match_retail_for_hits_and_misses(self):
        lsb = lsb_info()
        checked = 0
        for group in retail_groups():
            if group["action_id"] not in SCRIPTED:
                continue

            outcome = "miss" if group["miss"] == MISS else "hit"
            retail_has = group["with_4"] == group["results"] and group["results"] > 0
            lsb_has = bool(lsb[(group["action_id"], outcome)] & VALUE)
            with self.subTest(action=group["action_id"], message=group["message"], miss=group["miss"]):
                self.assertEqual(lsb_has, retail_has, group["lens_url"])
            checked += 1

        # Retail has hits and misses of all five actions.
        outcomes = {(g["action_id"], g["miss"] == MISS) for g in retail_groups() if g["action_id"] in SCRIPTED}
        self.assertEqual(outcomes, {(a, m) for a in SCRIPTED for m in (True, False)})
        self.assertGreater(checked, 0)

    def test_no_other_script_sends_it(self):
        """Value 4 in category 3 comes only from the scripts this test runs."""
        pattern = re.compile(r"action:info\([^,]+,\s*(4|xi\.action\.info\.ROUTINE_SWITCH)\s*\)")
        senders = set()
        for path in (REPO / "scripts").rglob("*.lua"):
            if "tests" in path.relative_to(REPO).parts:
                continue
            if pattern.search(path.read_text(encoding="utf-8", errors="replace")):
                senders.add(path.relative_to(REPO).as_posix())

        self.assertEqual(
            senders,
            {
                "scripts/globals/job_utils/dragoon.lua",
                "scripts/actions/weaponskills/last_stand.lua",
            },
        )


if __name__ == "__main__":
    unittest.main()

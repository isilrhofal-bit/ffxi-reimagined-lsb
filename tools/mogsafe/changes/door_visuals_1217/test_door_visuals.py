#!/usr/bin/env python3
"""
Checks the visuals (0x039) and door animations that LSB's scripts send when the Cermet Portal of
Grand Palace of Hu'Xzoi (34) and the holes in the sand of Quicksand Caves (208) open and close,
against every visit to those zones in evidence.jsonl.

decode_visuals.mjs (doors mode, ../zone_visuals_1217) made evidence.jsonl from the captures, and
../zone_visuals_1217/zone_in_visuals.lua runs the real scripts under luajit (no server, no
database): for the portal, what LSB runs when a character talks to an NPC
(src/map/ai/ai_container.cpp:151, luautils::OnTrigger at luautils.cpp:2864); for the holes, what
it runs when a character enters a trigger area (src/map/zone.cpp:1414,
luautils::OnTriggerAreaEnter at luautils.cpp:2774).

Retail, Cermet Portal (_iy9, 16916889; client index 408 in 2021 and 409 in 2025): the character
talks to it, crki on the portal at once, the portal opens 2 s later, closes 10 s after that, and
cryq on the portal as it closes. Before this change LSB had no script for it, so the talk opened
it at once for 7 s with no visual.

Retail, holes in the sand: sc02 on _5sm, sc03 on _5sn, sc04 on _5so, sc05 on _5sp, the hole opens
1.5 to 2 s later and closes about 9 s after that. Before this change LSB sent no visual and never
opened them.

    python3 -I tools/mogsafe/changes/door_visuals_1217/test_door_visuals.py
"""

import json
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import script_visuals  # noqa: E402

HUXZOI = 34
QUICKSAND_CAVES = 208
OPEN_DOOR = 8
CLOSE_DOOR = 9

CERMET_PORTAL = 16916889
CERMET_PORTAL_POS = (420.0, 480.0)
HUXZOI_SCRIPTS = "scripts/zones/Grand_Palace_of_HuXzoi/Zone.lua@scripts/zones/Grand_Palace_of_HuXzoi/npcs/_iy9.lua"

QUICKSAND_SCRIPT = "scripts/zones/Quicksand_Caves/Zone.lua"
# Hole id in LSB and the current client: (position x, z, trigger area, visual). The 2021
# captures number the holes 9 lower, so retail's are found by position.
SAND_HOLES = {
    17629729: (-136.75, -176.75, 34, "sc02"),  # _5sm
    17629730: (216.75, -16.75, 32, "sc03"),  # _5sn
    17629731: (496.75, -816.75, 30, "sc04"),  # _5so
    17629732: (816.75, -743.25, 31, "sc05"),  # _5sp
}
SAND_HOLE_5SL = 17629728
SAND_HOLE_5SL_POS = (-296.75, 416.75)
QUICKSAND_NPCS = REPO / "data/zones/quicksand_caves/npcs.yaml"

# A visual belongs to an opening when it comes this many ms or less before it.
LEAD_MS = 3000
# Captures before 2022 carry whole-second timestamps, so their delays are checked loosely.
WHOLE_SECONDS_BEFORE_MS = 1640995200000


def visits():
    with open(HERE / "evidence.jsonl", encoding="utf-8") as lines:
        return [json.loads(line) for line in lines]


def near(change, position, distance=5.0):
    return (
        change["x"] is not None
        and abs(change["x"] - position[0]) <= distance
        and abs(change["z"] - position[1]) <= distance
    )


class DoorVisuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = visits()
        cls.scripts = script_visuals(
            {
                f"{HUXZOI}:trigger": f"{HUXZOI_SCRIPTS}@{CERMET_PORTAL}",
                **{f"{QUICKSAND_CAVES}:area:{area}": QUICKSAND_SCRIPT for _, _, area, _ in SAND_HOLES.values()},
                f"{QUICKSAND_CAVES}:area:33": QUICKSAND_SCRIPT,
            }
        )

    def portal_cycles(self):
        """Each opening of the Cermet Portal: (row, talk before it, visuals, open, close)."""
        cycles = []
        for row in self.rows:
            if row["zone_id"] != HUXZOI:
                continue

            changes = [c for c in row["changes"] if near(c, CERMET_PORTAL_POS)]
            for opening in (c for c in changes if c["to"] == OPEN_DOOR):
                closing = next((c for c in changes if c["idx"] > opening["idx"] and c["to"] == CLOSE_DOOR), None)
                entity = opening["entity"]
                talks = [t for t in row["talks"] if t["entity"] == entity and t["idx"] < opening["idx"]]
                visuals = [v for v in row["visuals"] if v["caster"] == entity]
                cycles.append((row, talks[-1] if talks else None, visuals, opening, closing))
        return cycles

    def test_portal_retail(self):
        cycles = self.portal_cycles()
        self.assertEqual(len(cycles), 3)
        for row, talk, visuals, opening, closing in cycles:
            with self.subTest(capture=row["capture_id"], idx=opening["idx"]):
                self.assertIsNotNone(talk, "the character talked to the portal before it opened")
                self.assertIsNotNone(closing)
                before = [v for v in visuals if talk["idx"] < v["idx"] < opening["idx"]]
                after = [v for v in visuals if closing["idx"] <= v["idx"] and v["ts"] - closing["ts"] <= 2000]
                self.assertEqual({v["id"] for v in before}, {"crki"})
                self.assertEqual({v["id"] for v in after}, {"cryq"})
                self.assertTrue(all(v["target"] == v["caster"] for v in before + after))
                self.assertAlmostEqual(opening["ts"] - talk["ts"], 2000, delta=1000)
                self.assertAlmostEqual(closing["ts"] - opening["ts"], 10000, delta=1000)

    def test_portal_script_as_retail(self):
        self.assertEqual(
            self.scripts.get(f"{HUXZOI}:trigger"),
            (
                ("crki", f"near:{CERMET_PORTAL}", 0),
                ("anim:8", f"npc:{CERMET_PORTAL}", 2000),
                ("anim:9", f"npc:{CERMET_PORTAL}", 12000),
                ("cryq", f"near:{CERMET_PORTAL}", 12000),
            ),
        )

    def hole_openings(self):
        """Each opening of a hole in the sand: (row, hole, visuals on it shortly before, close)."""
        openings = []
        for row in self.rows:
            if row["zone_id"] != QUICKSAND_CAVES:
                continue

            for opening in (c for c in row["changes"] if c["to"] == OPEN_DOOR):
                hole = next((h for h, (x, z, _, _) in SAND_HOLES.items() if near(opening, (x, z), 1.0)), None)
                if hole is None:
                    continue

                entity = opening["entity"]
                closing = next(
                    (c for c in row["changes"] if c["entity"] == entity and c["idx"] > opening["idx"] and c["to"] == CLOSE_DOOR),
                    None,
                )
                visuals = [
                    v
                    for v in row["visuals"]
                    if v["caster"] == entity and v["idx"] < opening["idx"] and opening["ts"] - v["ts"] <= LEAD_MS
                ]
                openings.append((row, hole, visuals, opening, closing))
        return openings

    def test_holes_retail(self):
        openings = self.hole_openings()
        with_visual = [o for o in openings if o[2]]
        # Openings without a visual: the recorder was too far away to be sent it.
        self.assertEqual(len(openings), 7)
        self.assertEqual(len(with_visual), 5)
        found = Counter((hole, visuals[-1]["id"]) for _, hole, visuals, _, _ in with_visual)
        self.assertEqual(set(found), {(hole, values[3]) for hole, values in SAND_HOLES.items()})

        for row, hole, visuals, opening, closing in with_visual:
            with self.subTest(capture=row["capture_id"], idx=opening["idx"]):
                lead = opening["ts"] - visuals[-1]["ts"]
                if opening["ts"] >= WHOLE_SECONDS_BEFORE_MS:
                    self.assertGreaterEqual(lead, 1000)
                    self.assertLessEqual(lead, 2500)
                if closing is not None:
                    self.assertAlmostEqual(closing["ts"] - opening["ts"], 9000, delta=1500)

    def test_hole_5sl_never_opens(self):
        opened = [c for row in self.rows for c in row["changes"] if near(c, SAND_HOLE_5SL_POS, 1.0)]
        self.assertEqual(opened, [])

    def test_holes_spawned_and_closed(self):
        """
        Retail sends every hole closed except while it is open (_5sp: 9 in all 872 updates of
        BQHyzoHqtKJz, QpT9nhiuWg5O, lcuTa1IumJmZ, q9i7PY-G33s5 and jrlNIx0NiNxP outside its one
        opening), and the scripts open only a closed hole, so npcs.yaml must start them closed.

        Retail also sends entity updates for all five holes, so characters have them spawned.
        Their status byte (0x00E offset 0x20) is 2, HideFlag, in every one of those updates, in
        all 25 captures that hold any (ids 17629728 to 17629732; 17629719 to 17629723 in
        f3mV-xvnQTZ9 and MfwVDeOsha3O, which number them 9 lower). An NPC without a status line
        is Disappear (src/map/data/datasets/zones/npcs/dataset.cpp), which LSB writes as that
        byte, and a door with Disappear is spawned and updated (CNpcEntity::isHiddenDoor,
        ../door_status_1217). So they carry no status line and their look is a door; the harness
        prints a visual or animation on an NPC it does not spawn as unspawned:<id>, which
        test_holes_script_as_retail rejects.
        """
        text = QUICKSAND_NPCS.read_text(encoding="utf-8")
        for hole in (SAND_HOLE_5SL, *SAND_HOLES):
            with self.subTest(hole=hole):
                entry = text.split(f"\n  {hole}:\n", 1)[1].split("\n\n", 1)[0]
                self.assertIn("animation:    close_door", entry)
                self.assertIn("\n        type: door\n", entry)
                self.assertNotIn("\n    status:", entry)

    def test_holes_script_as_retail(self):
        for hole, (_, _, area, visual) in SAND_HOLES.items():
            with self.subTest(hole=hole):
                self.assertEqual(
                    self.scripts.get(f"{QUICKSAND_CAVES}:area:{area}"),
                    (
                        (visual, f"near:{hole}", 0),
                        ("anim:8", f"npc:{hole}", 1600),
                        ("anim:9", f"npc:{hole}", 10600),
                    ),
                )
        self.assertIsNone(self.scripts.get(f"{QUICKSAND_CAVES}:area:33"))


if __name__ == "__main__":
    unittest.main()

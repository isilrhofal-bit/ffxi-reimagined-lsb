#!/usr/bin/env python3
"""
Checks the zone-in visual (0x039) that the zone script of Ranguemont Pass (166) sends against every
retail zone-in in evidence.jsonl: fust on the character, at every zone-in from every entry.

It uses the harness of ../zone_visuals_1217: decode_visuals.mjs made evidence.jsonl from the
captures, and zone_in_visuals.lua runs the real Zone.lua's zone-in functions under luajit (no
server, no database).

Retail sends fust 44 to 61 packets (0.7 to 1.3 s; 3 to 4 s in captures with whole-second
timestamps) after the 0x00A, in the server's next packets after the client's zone-in replies
(0x00C, 0x05A). The packet count is smaller than in other zones because Ranguemont Pass sends fewer
packets in between; it is the zone-in's visual, as zone_visuals_1217 found for Pso'Xja. LSB sends
it from the zone's onGameOk, 490 ms after the client's 0x00C, the median retail delay
(../visual_timing_1217 checks that timing).

Retail sends it to the characters near the one zoning in as well: arrivals.jsonl (decode_visuals.mjs,
arrivals mode) holds the other characters who zoned in near the recorder, and the recorder got fust
on them. So the script sends it with entityVisualPacketInRange (to the character and everyone in
range), which the harness prints as "player+near".

    python3 -I tools/mogsafe/changes/zone_visuals_ranguemont_1217/test_zone_visuals_ranguemont.py
"""

import json
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import (  # noqa: E402
    ZONE_IN_WINDOW,
    script_visuals,
    zone_ins,
)

RANGUEMONT_PASS = 166
SCRIPT = "scripts/zones/Ranguemont_Pass/Zone.lua"

# The one capture without any 0x039: its recorder kept none, so its zone-in says nothing.
UNRECORDED = "kb4Yckiw69Mj"

# The one other character who arrived at an entry point without fust reaching the recorder,
# 41722 packets after the recorder's own zone-in; why is not known.
ARRIVAL_WITHOUT_FUST = ("DMvm06Zg4027", 1278032)


def own_visuals(row):
    """The zone-in's visuals on the character itself, in order, within the zone-in window."""
    return tuple(
        (visual["id"], "player")
        for visual in row["visuals"]
        if visual["idx"] - row["idx"] <= ZONE_IN_WINDOW
        and visual["caster"] == row["char_id"]
        and visual["target"] == row["char_id"]
    )


class ZoneVisualsRanguemont(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = zone_ins(HERE)
        cls.recorded = [row for row in cls.rows if row["capture_0x039"] > 0]

    def test_evidence_counts(self):
        self.assertEqual(len(self.rows), 78)
        self.assertEqual(len(self.recorded), 77)
        unrecorded = [row for row in self.rows if row["capture_0x039"] == 0]
        self.assertEqual([row["capture_id"] for row in unrecorded], [UNRECORDED])
        self.assertEqual(unrecorded[0]["visuals"], [])

    def test_every_zone_in_fust_on_the_character(self):
        found = Counter(own_visuals(row) for row in self.recorded)
        self.assertEqual(found, {(("fust", "player"),): 77})

    def test_from_every_entry(self):
        """The zone-ins came from nine zones, walking in and by teleport, and all got fust."""
        entries = Counter(row["prev_zone"] for row in self.recorded)
        self.assertEqual(set(entries), {26, 53, 100, 101, 111, 126, 172, 191, 243})

    def test_fust_reaches_characters_near(self):
        """Other characters zoning in near the recorder: fust on them reached the recorder."""
        with open(HERE / "arrivals.jsonl", encoding="utf-8") as lines:
            arrivals = [json.loads(line) for line in lines]

        found = Counter(
            tuple((visual["id"], visual["caster"] == visual["target"] == row["char_id"]) for visual in row["visuals"])
            for row in arrivals
        )
        self.assertEqual(found, {(("fust", True),): 7, (): 1})
        without = [(row["capture_id"], row["idx"]) for row in arrivals if not row["visuals"]]
        self.assertEqual(without, [ARRIVAL_WITHOUT_FUST])

    def test_binding_sends_in_range(self):
        """The harness stands in for entityVisualPacketInRange; the server must have it, sending to
        the character and to everyone in range (CHAR_INRANGE_SELF)."""
        source = (REPO / "src/map/lua/lua_base_entity.cpp").read_text(encoding="utf-8")
        self.assertIn('SOL_REGISTER("entityVisualPacketInRange", CLuaBaseEntity::entityVisualPacketInRange);', source)
        body = source.split("void CLuaBaseEntity::entityVisualPacketInRange(", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("CHAR_INRANGE_SELF, std::make_unique<GP_SERV_COMMAND_MAPSCHEDULOR>(m_PBaseEntity", body)

    def test_script_as_retail(self):
        found = script_visuals({RANGUEMONT_PASS: SCRIPT})
        self.assertEqual(found.get(RANGUEMONT_PASS), (("fust", "player+near"),))


if __name__ == "__main__":
    unittest.main()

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
it from afterZoneIn, 4 s after the zone-in, as it sends the other zones' zone-in visuals.

    python3 -I tools/mogsafe/changes/zone_visuals_ranguemont_1217/test_zone_visuals_ranguemont.py
"""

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

# NPC ids are 0x1000000 and up; a lower caster id is a character's.
NPC_ID_MIN = 0x1000000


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

    def test_other_visuals_in_the_window_are_other_characters_fust(self):
        """
        The only other visuals near a zone-in are fust on three other characters who zoned in
        with the recorder (cALrWqO4ETyY), which a character's own zone-in does not send.
        """
        others = [
            (row["capture_id"], visual["id"], visual["caster"] < NPC_ID_MIN)
            for row in self.recorded
            for visual in row["visuals"]
            if visual["idx"] - row["idx"] <= ZONE_IN_WINDOW and visual["caster"] != row["char_id"]
        ]
        self.assertEqual(others, [("cALrWqO4ETyY", "fust", True)] * 3)

    def test_script_as_retail(self):
        found = script_visuals({RANGUEMONT_PASS: SCRIPT})
        self.assertEqual(found.get(RANGUEMONT_PASS), (("fust", "player"),))


if __name__ == "__main__":
    unittest.main()

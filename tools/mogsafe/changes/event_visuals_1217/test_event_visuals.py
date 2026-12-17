#!/usr/bin/env python3
"""
Checks the entity visuals (0x039) that LSB's scripts send when an event ends against every
retail event end in The Garden of Ru'Hmet (35), Arrapago Reef (54) and Ranguemont Pass (166):
2,036 ends in 118 captures that recorded 0x039 (evidence.jsonl, from snapshots/event_ends.json).

It uses the harness of ../zone_visuals_1217: decode_visuals.mjs (events mode) made evidence.jsonl
from the captures, and zone_in_visuals.lua runs the onEventFinish that the map server runs for an
event end (its header cites the server's path) under luajit, without server or database.

Retail sends visuals after four events of these zones, and after no other:
- Ru'Hmet, event 156 (trigger area 2) with option 1: clop and slp1 on the character, 1 s later.
- Arrapago Reef, event 13 (the zone-in cutscene of Prevalence of Pirates) with option 0, and
  event 15 (Testing the Waters) with option 1: 1pb1 and 2pb1 with ids 0, 0.4 to 1 s later.
- Ranguemont Pass, Myffore's event 1 with option 0 (which opens the Granite Door): fust and fued
  on the Stone Plat at once, and fust again 12 to 13 s later.

    python3 -I tools/mogsafe/changes/event_visuals_1217/test_event_visuals.py
"""

import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import (  # noqa: E402
    script_visuals,
    zone_ins,
)

RUHMET = 35
ARRAPAGO = 54
RANGUEMONT = 166

RUHMET_ZONE = "scripts/zones/The_Garden_of_RuHmet/Zone.lua"
ARRAPAGO_ZONE = "scripts/zones/Arrapago_Reef/Zone.lua"
RANGUEMONT_ZONE = "scripts/zones/Ranguemont_Pass/Zone.lua"
MYFFORE = "scripts/zones/Ranguemont_Pass/npcs/Myffore.lua"
MYFFORE_ID = 17457338
STONE_PLAT_ID = 17457341

# (zone, event, option) -> what retail sends after the end: (visual, caster) in order, the caster
# "player" for the character, 0 for ids 0, or the NPC's id; and how many ends show it, besides
# those in EXCEPTIONS.
RETAIL = {
    (RUHMET, 156, 1): ((("clop", "player"), ("slp1", "player")), 1),
    (ARRAPAGO, 13, 0): ((("1pb1", 0), ("2pb1", 0)), 6),
    (ARRAPAGO, 15, 1): ((("1pb1", 0), ("2pb1", 0)), 7),
    (RANGUEMONT, 1, 0): ((("fust", STONE_PLAT_ID), ("fued", STONE_PLAT_ID), ("fust", STONE_PLAT_ID)), 4),
}

# Ends whose visuals differ from the rest, and why.
EXCEPTIONS = {
    # Event 13: the pair arrives twice, 1 s and 2 s after the end; the six other ends get it once.
    ("B2UgsY8LZ7IX", 3490): (("1pb1", 0), ("2pb1", 0), ("1pb1", 0), ("2pb1", 0)),
    # Ranguemont Pass event 2: the second fust of a Stone Plat cycle that began 6 s before this
    # end (fust and fued at packet 21182, after no event of the recorder's), 11 s after its start.
    ("mcFV8UvFevEz", 21341): (("fust", STONE_PLAT_ID),),
    # Ranguemont Pass event 1 in a capture of 2025-08 that numbers the Stone Plat 17457340.
    ("Dqn8GijoGm3k", 114): (("fust", 17457340), ("fued", 17457340), ("fust", 17457340)),
}

# The scripts' delays are 0 or a timer's; the retail ones come from timestamps that a third of
# the captures round to whole seconds, so a retail visual may come up to this much later.
DELAY_TOLERANCE_MS = 1000


def retail(row):
    """The visuals after an end, in order: (id, "player", 0 or the caster's id)."""
    found = []
    for visual in row["visuals"]:
        on_character = visual["caster"] == row["char_id"] and visual["target"] == row["char_id"]
        found.append((visual["id"], "player" if on_character else visual["caster"]))
    return tuple(found)


# The option the client sends when the player cancels an event.
CANCEL = 1073741824


def visual_calls(calls):
    """The harness lines of an event end that are visuals, without its "zone:<id>" lines."""
    return tuple(call for call in calls if not call[0].startswith("zone:"))


def script_value(calls):
    """A script's calls in the form of retail(): "none" is ids 0, "near:<id>" the NPC's id."""
    found = []
    for command, who, _ in visual_calls(calls):
        if who == "none":
            who = 0
        elif who.startswith("near:") or who.startswith("npc:"):
            who = int(who.split(":")[1])
        found.append((command, who))
    return tuple(found)


def event_key(zone, csid, option):
    return f"{zone}:event:{csid}:{option}"


class EventVisuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = zone_ins(HERE, "event_ends")
        cls.recorded = [row for row in cls.rows if row["capture_0x039"] > 0]
        scripts = {
            RUHMET: RUHMET_ZONE,
            ARRAPAGO: ARRAPAGO_ZONE,
            RANGUEMONT: f"{RANGUEMONT_ZONE}@{MYFFORE}@{MYFFORE_ID}",
        }
        # Every option the archive shows for an event that retail follows with visuals, and the
        # cancel option, so a condition broader than retail's shows up as visuals.
        cls.other_options = {}
        for (zone, csid, option) in RETAIL:
            seen = {row["option"] for row in cls.rows if (row["zone_id"], row["event_id"]) == (zone, csid)}
            cls.other_options[(zone, csid)] = sorted((seen | {CANCEL}) - {option})
        targets = {}
        for (zone, csid, option) in RETAIL:
            targets[event_key(zone, csid, option)] = scripts[zone]
            for other in cls.other_options[(zone, csid)]:
                targets[event_key(zone, csid, other)] = scripts[zone]
        # Event 14 of Arrapago Reef, between events 13 and 15, and Ru'Hmet's teleport event 155.
        targets[event_key(ARRAPAGO, 14, 0)] = ARRAPAGO_ZONE
        targets[event_key(RUHMET, 155, 0)] = RUHMET_ZONE
        cls.targets = targets
        cls.calls = script_visuals(targets)

    def test_evidence_counts(self):
        self.assertEqual(len(self.rows), 2036)
        self.assertEqual(len({row["capture_id"] for row in self.rows}), 118)
        self.assertEqual(Counter(row["zone_id"] for row in self.rows), {ARRAPAGO: 1805, RUHMET: 140, RANGUEMONT: 91})

    def test_retail_sends_visuals_after_these_events_only(self):
        found = {}
        for row in self.recorded:
            visuals = retail(row)
            if not visuals or (row["capture_id"], row["idx"]) in EXCEPTIONS:
                continue
            found.setdefault((row["zone_id"], row["event_id"], row["option"]), Counter())[visuals] += 1
        expected = {key: Counter({visuals: count}) for key, (visuals, count) in RETAIL.items()}
        self.assertEqual(found, expected)

    def test_exceptions_are_exact(self):
        for (capture_id, idx), visuals in EXCEPTIONS.items():
            row = next(row for row in self.recorded if (row["capture_id"], row["idx"]) == (capture_id, idx))
            self.assertEqual(retail(row), visuals, row["lens_url"])

    def test_every_end_of_these_events_gets_them(self):
        """No end of the four events with retail's option goes without visuals."""
        for (zone, csid, option), (_, count) in RETAIL.items():
            ends = [
                row for row in self.recorded
                if (row["zone_id"], row["event_id"], row["option"]) == (zone, csid, option)
                and (row["capture_id"], row["idx"]) not in EXCEPTIONS
            ]
            with self.subTest(zone=zone, csid=csid):
                self.assertEqual([row["lens_url"] for row in ends if not row["visuals"]], [])
                self.assertEqual(len(ends), count)

    def test_scripts_send_what_retail_sends(self):
        for (zone, csid, option), (visuals, _) in RETAIL.items():
            with self.subTest(zone=zone, csid=csid, option=option):
                self.assertEqual(script_value(self.calls.get(event_key(zone, csid, option), ())), visuals)

    def test_scripts_send_nothing_after_other_options(self):
        """
        For each event retail follows with visuals, every other option the archive shows for it,
        and the cancel option, gets no visual from the scripts.
        """
        self.assertEqual(self.other_options[(ARRAPAGO, 13)], [CANCEL])
        self.assertEqual(self.other_options[(ARRAPAGO, 15)], [CANCEL])
        for (zone, csid), options in self.other_options.items():
            for option in options:
                with self.subTest(zone=zone, csid=csid, option=option):
                    self.assertEqual(visual_calls(self.calls.get(event_key(zone, csid, option), ())), ())

    def test_scripts_send_nothing_after_other_events(self):
        for key in (event_key(ARRAPAGO, 14, 0), event_key(RUHMET, 155, 0)):
            with self.subTest(key=key):
                self.assertEqual(visual_calls(self.calls.get(key, ())), ())

    def test_visuals_reach_the_client_before_a_zone_change(self):
        """
        Event 15 with option 1 moves the character to Talacca Cove (57) in its mission handler,
        which the server runs before the zone's onEventFinish. Visuals queued during the event
        end go out in the reply to the client's 0x05B, before the zone tick clears the queue;
        a visual delayed by a timer after the zone change is requested would be lost
        (zone_in_visuals.lua, step 4). So at every end that requests a zone change, each visual
        must be sent at once.
        """
        calls = self.calls[event_key(ARRAPAGO, 15, 1)]
        self.assertIn(("zone:57", "player", 0), calls)
        self.assertEqual(visual_calls(calls), (("1pb1", "none", 0), ("2pb1", "none", 0)))
        for key, calls in self.calls.items():
            if any(command.startswith("zone:") for command, _, _ in calls):
                with self.subTest(key=key):
                    self.assertEqual([call for call in visual_calls(calls) if call[2] > 0], [])

    def test_timing(self):
        """Each script visual comes at retail's time after the end, within DELAY_TOLERANCE_MS."""
        for (zone, csid, option) in RETAIL:
            delays = [ms for _, _, ms in visual_calls(self.calls[event_key(zone, csid, option)])]
            rows = [
                row for row in self.recorded
                if (row["zone_id"], row["event_id"], row["option"]) == (zone, csid, option)
                and (row["capture_id"], row["idx"]) not in EXCEPTIONS
            ]
            for row in rows:
                with self.subTest(url=row["lens_url"]):
                    retail_ms = [visual["dt_ms"] for visual in row["visuals"]]
                    self.assertEqual(len(retail_ms), len(delays))
                    for script_ms, seen_ms in zip(delays, retail_ms):
                        self.assertGreaterEqual(seen_ms, script_ms)
                        self.assertLessEqual(seen_ms - script_ms, DELAY_TOLERANCE_MS)

    def test_harness_loads_what_the_server_loads(self):
        """
        LoadEventScript order: the NPC script's onEventFinish when it has one, else the zone's;
        the option and csid reach it, and npc is the NPC.
        """
        fixtures = HERE / "fixtures" / "Some_Zone"
        zone = fixtures / "Zone.lua"
        found = script_visuals({
            "1:event:7:3": zone,
            "2:event:7:4": f"{zone}@{fixtures / 'npcs' / 'With_Finish.lua'}@17000001",
            "3:event:7:5": f"{zone}@{fixtures / 'npcs' / 'Without_Finish.lua'}@17000002",
        })
        self.assertEqual(found["1:event:7:3"], (("z003", "player", 0),))
        self.assertEqual(found["2:event:7:4"], (("n007", "npc:17000001", 0),))
        self.assertEqual(found["3:event:7:5"], (("z005", "player", 0),))

    def test_myffore_visuals_go_to_everyone_near(self):
        """
        The Stone Plat's visuals reach characters whose own event did not start them (the
        exception at mcFV8UvFevEz 21341 is one), so the script sends them to everyone in range.
        """
        calls = visual_calls(self.calls[event_key(RANGUEMONT, 1, 0)])
        self.assertTrue(all(who.startswith("near:") for _, who, _ in calls))

    def test_only_zone_scripts_send_visuals(self):
        """
        zone_in_visuals.lua runs only the zone's or NPC's onEventFinish; the mission and quest
        handlers that InteractionGlobal runs beside it must send no 0x039.
        """
        output = subprocess.run(
            ["grep", "-rlE", r"entityVisualPacket|SendEntityVisualPacket", "scripts"],
            cwd=REPO,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split()
        outside = [
            path for path in output
            if not path.startswith(("scripts/zones/", "scripts/commands/"))
            and path not in ("scripts/enum/animation_string.lua", "scripts/specs/core/CBaseEntity.lua",
                             "scripts/specs/core/Globals.lua")
        ]
        self.assertEqual(outside, [])


if __name__ == "__main__":
    unittest.main()

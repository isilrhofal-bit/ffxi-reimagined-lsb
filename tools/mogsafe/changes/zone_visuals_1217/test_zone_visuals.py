#!/usr/bin/env python3
"""
Checks the zone-in visuals (0x039) that the zone scripts of Pso'Xja (9), The Shrouded Maw (10)
and Full Moon Fountain (170) send against every retail zone-in in evidence.jsonl.

No map server and no database: zone_in_visuals.lua runs the zone-in functions of each real
Zone.lua that the map server calls (onInstanceZoneIn in an instance zone, onZoneIn, afterZoneIn)
under luajit with a stand-in player and prints the player:entityVisualPacket() calls. A call that
passes the player makes the packet carry the character's id as caster and target
(src/map/packets/s2c/0x039_mapschedulor.cpp), which is what retail sends; a call without an
entity sends ids 0.

Retail sends these visuals to the character zoning in only: arrivals.jsonl (decode_visuals.mjs,
arrivals mode) holds the other characters who zoned in near the recorder in these captures, and
no visual on any of them reached the recorder. In Ranguemont Pass the same reading finds fust on
them (../zone_visuals_ranguemont_1217). The harness prints a send to the character alone
(entityVisualPacket) as "player" and one to everyone in range (entityVisualPacketInRange) as
"player+near", so the script checks below also check the recipients.

    python3 -I tools/mogsafe/changes/zone_visuals_1217/test_zone_visuals.py
"""

import json
import shutil
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.snapshot import Change  # noqa: E402

PSOXJA = 9
SHROUDED_MAW = 10
FULL_MOON_FOUNTAIN = 170

# A zone-in's own visuals arrive 93 to 173 packets after its 0x00A in every capture. Visuals
# later in a visit belong to something else: the Shrouded Maw battlefield sends byc1 to byc8 and
# bya1 to bya8 on its tiles (NPCs) more than 1,000 packets in.
ZONE_IN_WINDOW = 300

# Full Moon Fountain zone-ins before this time (2019-01-01 UTC) received no visuals. They are
# the five 2018 PacketViewer zone-ins in four captures (exZcW7qYsOs0, Xd6Hd9hL6s9C,
# OUrXCgzBaMhp, MfwVDeOsha3O twice); every later one, from 2025-10 on, received kilk, izum and
# hast on the character. Pso'Xja
# zone-ins of 2018 recorded the same way do carry their visuals, so the tool did record 0x039.
FULL_MOON_FOUNTAIN_SINCE_MS = 1546300800000


def zone_ins(change_dir=HERE, query="zone_ins"):
    """
    Every evidence row of a change, with lens_url and the other columns of its snapshot (ts_ms
    for zone_ins) added. query names the snapshot: zone_ins, or event_ends for event_visuals_1217.
    """
    snapshot = {
        (row["capture_id"], row["idx"]): row
        for row in Change(change_dir).load(query).records()
    }
    rows = []
    with open(change_dir / "evidence.jsonl") as file:
        for line in file:
            row = json.loads(line)
            known = snapshot.pop((row["capture_id"], row["idx"]))
            # The snapshot fills what the capture could not give, such as the zone of an event
            # end in a capture that starts inside the zone, before any 0x00A.
            for column, value in known.items():
                if row.get(column) is None:
                    row[column] = value
            rows.append(row)
    if snapshot:
        raise AssertionError(f"rows of the snapshot missing from evidence.jsonl: {sorted(snapshot)[:5]}")
    return rows


def retail_visuals(row, window=ZONE_IN_WINDOW):
    """The zone-in's own visuals, in order, each id once: (id, 'player' or the caster id)."""
    seen = []
    for visual in row["visuals"]:
        if visual["idx"] - row["idx"] > window:
            break
        on_character = visual["caster"] == row["char_id"] and visual["target"] == row["char_id"]
        item = (visual["id"], "player" if on_character else visual["caster"])
        if item not in seen:
            seen.append(item)
    return tuple(seen)


def script_visuals(zone_scripts=()):
    """
    {zone id: ((visual id, entity), ...)} from the zone scripts' zone-in functions: those of
    Pso'Xja, The Shrouded Maw and Full Moon Fountain, or of zone_scripts ({zone id: script}).
    A zone id given as "<id>:moghouse" runs the zone-in into its Mog House and stays a string.
    A key "<id>:event:<csid>:<option>" runs the end of that event instead (zone_in_visuals.lua's
    header), and its calls carry a third item, the delay in milliseconds.
    """
    luajit = shutil.which("luajit")
    if luajit is None:
        raise unittest.SkipTest("luajit is not installed")
    output = subprocess.run(
        [luajit, str(HERE / "zone_in_visuals.lua")]
        + [f"{zone}={script}" for zone, script in dict(zone_scripts).items()],
        cwd=REPO,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    calls = {}
    for line in output.splitlines():
        zone, command, entity, *delay = line.split("\t")
        call = (command, entity) + tuple(int(ms) if ms.isdigit() else ms for ms in delay)
        calls.setdefault(int(zone) if zone.isdigit() else zone, []).append(call)
    return {zone: tuple(found) for zone, found in calls.items()}


class ZoneVisuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = zone_ins()
        cls.scripts = script_visuals()

    def retail(self, zone, since_ms=0):
        found = Counter(
            retail_visuals(row) for row in self.rows if row["zone_id"] == zone and row["ts_ms"] >= since_ms
        )
        self.assertEqual(len(found), 1, f"zone {zone}: retail zone-ins differ: {found}")
        return found

    def test_evidence_counts(self):
        counts = Counter(row["zone_id"] for row in self.rows)
        self.assertEqual(counts, {PSOXJA: 414, SHROUDED_MAW: 45, FULL_MOON_FOUNTAIN: 62})

    def test_psoxja(self):
        found = self.retail(PSOXJA)
        self.assertEqual(found, {(("brmp", "player"), ("lirp", "player")): 414})
        self.assertEqual(self.scripts.get(PSOXJA), next(iter(found)))

    def test_shrouded_maw(self):
        found = self.retail(SHROUDED_MAW)
        self.assertEqual(found, {(("kill", "player"),): 45})
        self.assertEqual(self.scripts.get(SHROUDED_MAW), next(iter(found)))

    def test_full_moon_fountain(self):
        found = self.retail(FULL_MOON_FOUNTAIN, FULL_MOON_FOUNTAIN_SINCE_MS)
        self.assertEqual(found, {(("kilk", "player"), ("izum", "player"), ("hast", "player")): 57})
        self.assertEqual(self.scripts.get(FULL_MOON_FOUNTAIN), next(iter(found)))

    def test_full_moon_fountain_2018(self):
        early = [
            row for row in self.rows
            if row["zone_id"] == FULL_MOON_FOUNTAIN and row["ts_ms"] < FULL_MOON_FOUNTAIN_SINCE_MS
        ]
        self.assertEqual(len(early), 5)
        self.assertTrue(all(row["visuals"] == [] for row in early))

    def test_recipients_character_only(self):
        with open(HERE / "arrivals.jsonl", encoding="utf-8") as lines:
            arrivals = [json.loads(line) for line in lines]

        found = Counter((row["zone_id"], len(row["visuals"])) for row in arrivals)
        self.assertEqual(found, {(PSOXJA, 0): 187, (SHROUDED_MAW, 0): 11, (FULL_MOON_FOUNTAIN, 0): 7})

    def test_no_zero_ids_in_retail(self):
        zero = [
            row["lens_url"] for row in self.rows
            if any(visual["caster"] == 0 for visual in row["visuals"])
        ]
        self.assertEqual(zero, [])


if __name__ == "__main__":
    unittest.main()

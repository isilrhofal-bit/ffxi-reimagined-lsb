#!/usr/bin/env python3
"""
Checks when three things happen in LSB against retail: the Ranguemont Pass fust after a zone-in,
the opening of The Shrouded Maw's tiles after their byc/bya visuals, and the fall through a
Quicksand Caves hole in the sand.

evidence.jsonl holds, for every visit of snapshots/visits.json, the visit's packets with their
times, read from the captures' .xicap files (../zone_visuals_1217/decode_visuals.mjs, timing
mode; its header lists the fields). Times are the capture's, so on the recorder's side: what
the server decides shows as the time between two packets it sends, or between a client packet
and the server's answer. Captures whose times are whole seconds (start_ms a multiple of 1000:
the older recorders) are left out of every median.

The scripts' side comes from ../zone_visuals_1217/zone_in_visuals.lua: its timing mode for the
zone-in (with the packet each delay counts from), its mob mode for Diabolos's tile drop and its
area mode for the holes. A script's delay is not when the client sees the packet, so the tests
model the map server:
- It runs an entity's timers on the zone tick (CZone::createZoneTimers, kLogicUpdateInterval,
  400 ms; CAIActionQueue::checkAction runs a timer at the first tick after its deadline).
- It sends only in reply to a client datagram (MapNetworking::handle_incoming_packet), and runs a
  character's due timers when one arrives (MapNetworking::parse), so what a character's timer
  sends goes in the reply to the first datagram after its deadline.
For the fust the model takes, from each retail zone-in, when the client sent its datagrams after
its 0x00C and the round trip (the server's first packet after the 0x00C), and gives the time the
fust would reach that client from LSB.

    python3 -I tools/mogsafe/changes/visual_timing_1217/test_visual_timing.py
"""

import json
import statistics
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import script_visuals  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

SHROUDED_MAW = 10
RANGUEMONT_PASS = 166
QUICKSAND_CAVES = 208
NPC_ID_MIN = 0x1000000

# A modelled median may differ from the retail median by this much.
TOLERANCE_MS = 50

# The zone tick, on which the map server runs an entity's timers (kLogicUpdateInterval).
TICK_MS = 400

# Client packets less than this apart are taken as one datagram (the recorder times each packet).
DATAGRAM_MS = 5

# Share of retail's zone-ins whose modelled fust must fall within retail's range.
FUST_IN_RANGE = 0.95

# A zone-in's own fust comes 44 to 61 packets after its 0x00A (../zone_visuals_ranguemont_1217).
ZONE_IN_WINDOW = 300

# The tile visuals of one drop come two packets apart; a gap above this starts another drop.
DROP_GAP = 100

# A fall: the character's own position (c2s 0x015) keeps x and z and drops by more than this
# (the height grows downward), within FALL_MS after a hole opens.
FALL_YALMS = 10
FALL_MS = 3000

# Each Diabolos script with the id of its first battlefield's mob (the first spawns of the
# templates Diabolos_DN and Diabolos_WD in data/zones/the_shrouded_maw/mobs.yaml), so that each
# drops the first battlefield's tiles, byc1 to byc8 on 16818260 to 16818267, as in retail's drops.
# Diabolos.lua counts from Diabolos_DN's first id (ID.mob.DIABOLOS).
DIABOLOS = {
    "scripts/zones/The_Shrouded_Maw/mobs/Diabolos.lua": 16818177,
    "scripts/zones/The_Shrouded_Maw/mobs/Diabolos_DN.lua": 16818177,
    "scripts/zones/The_Shrouded_Maw/mobs/Diabolos_WD.lua": 16818204,
}
QUICKSAND = "scripts/zones/Quicksand_Caves/Zone.lua"
# The trigger areas that LSB's script moved a character from (setPos). Area 33, at the hole _5sl,
# opens nothing: retail never opens that hole (../door_visuals_1217).
HOLE_AREAS = (30, 31, 32, 33, 34)
OPENING_AREAS = (30, 31, 32, 34)


def lens(capture_id, idx):
    return f"https://lens.sruon.dev/c/{capture_id}#packet={idx}"


def visits():
    """The evidence rows, each with its snapshot row's start_ms and whether its times are ms."""
    starts = {
        (row["capture_id"], row["idx"]): row["start_ms"]
        for row in Change(HERE).load("visits").records()
    }
    rows = []
    with open(HERE / "evidence.jsonl", encoding="utf-8") as lines:
        for line in lines:
            row = json.loads(line)
            row["start_ms"] = starts.pop((row["capture_id"], row["idx"]))
            row["ms"] = row["start_ms"] % 1000 != 0
            rows.append(row)
    if starts:
        raise AssertionError(f"rows of the snapshot missing from evidence.jsonl: {sorted(starts)[:5]}")
    return rows


def fust_delays(rows):
    """Per Ranguemont zone-in with its own fust: (from 0x00A, from c2s 0x00C, lens_url)."""
    found = []
    for row in rows:
        if row["zone_id"] != RANGUEMONT_PASS or not row["zone_in"] or not row["gameok"]:
            continue
        fust = [
            visual for visual in row["visuals"]
            if visual["id"] == "fust" and visual["caster"] == row["char_id"]
            and visual["idx"] - row["zone_in"]["idx"] <= ZONE_IN_WINDOW
        ]
        if fust:
            found.append((
                fust[0]["ts"] - row["zone_in"]["ts"],
                fust[0]["ts"] - row["gameok"]["ts"],
                lens(row["capture_id"], fust[0]["idx"]),
                row["ms"],
            ))
    return found


def datagrams_and_round_trip(row):
    """For a zone-in: the times the client sent a datagram after its 0x00C, and the round trip, in ms from the 0x00C."""
    gameok = row["gameok"]["ts"]
    sent = []
    for ts in row["after_gameok"]["c2s"]:
        if ts - gameok > DATAGRAM_MS and (not sent or ts - gameok - sent[-1] > DATAGRAM_MS):
            sent.append(ts - gameok)
    return sent, row["after_gameok"]["first_s2c"] - gameok


def modelled_fust(rows, delay):
    """
    For each timed Ranguemont zone-in with its own fust: when LSB's fust, sent by a character's
    timer of this delay started at the 0x00C, would reach the client. The timer is due delay after
    the 0x00C reaches the server; the first datagram the client sends after delay reaches the server
    after that and runs it, and the reply takes the rest of the round trip.
    """
    found = []
    for row in rows:
        if row["zone_id"] != RANGUEMONT_PASS or not row["zone_in"] or not row["gameok"] or not row["ms"]:
            continue
        if not [v for v in row["visuals"] if v["id"] == "fust" and v["caster"] == row["char_id"]]:
            continue
        sent, round_trip = datagrams_and_round_trip(row)
        found.append(next(ts for ts in sent if ts > delay) + round_trip)
    return found


def tick_after(delay):
    """When a timer of this delay, started on a zone tick, runs: the first later tick past its deadline."""
    return (delay // TICK_MS + 1) * TICK_MS


def tile_drops(rows):
    """Per drop of The Shrouded Maw's tiles: (median ms from a tile's visual to its opening, lens_url, ms)."""
    drops = []
    for row in rows:
        if row["zone_id"] != SHROUDED_MAW:
            continue
        groups = []
        for visual in row["visuals"]:
            if visual["caster"] < NPC_ID_MIN or not visual["id"].startswith(("byc", "bya", "byb")):
                continue
            if groups and visual["idx"] - groups[-1][-1]["idx"] < DROP_GAP:
                groups[-1].append(visual)
            else:
                groups.append([visual])
        for group in groups:
            delays = []
            for visual in group:
                opened = [
                    change for change in row["changes"]
                    if change["entity"] == visual["caster"] and change["to"] == 8 and change["idx"] > visual["idx"]
                ]
                if opened:
                    delays.append(opened[0]["ts"] - visual["ts"])
            drops.append((len(group), len(delays), statistics.median(delays), lens(row["capture_id"], group[0]["idx"]), row["ms"]))
    return drops


def falls(rows):
    """
    Per fall of the recorder through a hole in the sand: (ms from the hole's opening to the
    recorder's first position below it, the 0x05B positions the server sent the recorder from the
    hole's visual to the fall, lens_url of the fall, ms).
    """
    found = []
    for row in rows:
        if row["zone_id"] != QUICKSAND_CAVES:
            continue
        for change in row["changes"]:
            if change["to"] != 8:
                continue
            for jump in row["jumps"]:
                (x0, z0, h0), (x1, z1, h1) = jump["from"], jump["to"]
                if (
                    0 <= jump["ts"] - change["ts"] <= FALL_MS and jump["idx"] > change["idx"]
                    and abs(x1 - x0) < 0.1 and abs(z1 - z0) < 0.1 and h1 - h0 > FALL_YALMS
                ):
                    visual = max(
                        (v for v in row["visuals"] if v["caster"] == change["entity"] and v["idx"] < change["idx"]),
                        key=lambda v: v["idx"],
                    )
                    wpos = [w for w in row["wpos"] if visual["idx"] <= w["idx"] <= jump["idx"]]
                    found.append((jump["ts"] - change["ts"], wpos, lens(row["capture_id"], jump["idx"]), row["ms"]))
    return found


class VisualTiming(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = visits()

    def test_ranguemont_fust_after_gameok(self):
        found = fust_delays(self.rows)
        timed = [item for item in found if item[3]]
        self.assertEqual((len(found), len(timed)), (77, 70))
        from_login = [item[0] for item in timed]
        from_gameok = [item[1] for item in timed]
        # Retail times fust from the client's 0x00C: 399 to 569 ms after it, against 662 to
        # 1295 ms after the 0x00A, which follows how long the client took to load the zone.
        self.assertEqual((min(from_gameok), max(from_gameok)), (399, 569))
        self.assertEqual((min(from_login), max(from_login)), (662, 1295))
        median = statistics.median(from_gameok)
        self.assertEqual(median, 491)

        script = script_visuals({f"{RANGUEMONT_PASS}:timing": "scripts/zones/Ranguemont_Pass/Zone.lua"})
        calls = script[f"{RANGUEMONT_PASS}:timing"]
        self.assertEqual([call[:2] + call[3:] for call in calls], [("fust", "player+near", "0x00C")])

        # The map server runs a character's due timers on each datagram, not only on the tick.
        parse = (REPO / "src/map/map_networking.cpp").read_text(encoding="utf-8")
        self.assertIn("PChar->PAI->checkTimers(arrival);", parse)

        modelled = sorted(modelled_fust(self.rows, calls[0][2]))
        self.assertEqual(len(modelled), 70)
        in_range = sum(min(from_gameok) <= ms <= max(from_gameok) for ms in modelled)
        self.assertGreaterEqual(in_range / len(modelled), FUST_IN_RANGE, modelled)

        # No other delay brings LSB's fusts closer to retail's median on average.
        def mean_distance(delay):
            return statistics.mean(abs(ms - median) for ms in modelled_fust(self.rows, delay))

        best = min(mean_distance(delay) for delay in range(0, 1000, 10))
        self.assertEqual(mean_distance(calls[0][2]), best)

    def test_shrouded_maw_tiles_open(self):
        drops = tile_drops(self.rows)
        self.assertEqual({(drop[0], drop[1]) for drop in drops}, {(8, 8)})
        timed = [drop[2] for drop in drops if drop[4]]
        self.assertEqual((len(drops), len(timed)), (34, 27))
        median = statistics.median(timed)
        self.assertEqual(median, 3170.5)

        for path, mob_id in DIABOLOS.items():
            with self.subTest(script=path):
                key = f"{SHROUDED_MAW}:mob"
                calls = script_visuals({key: f"scripts/zones/The_Shrouded_Maw/Zone.lua@{path}@{mob_id}"})[key]
                opens = [call for call in calls if call[0] == "anim:8"]
                visuals = [call for call in calls if call[0].startswith(("byc", "bya", "byb"))]
                self.assertEqual([call[:2] for call in visuals], [(f"byc{n}", f"near:{16818259 + n}") for n in range(1, 9)])
                self.assertEqual({call[2] for call in visuals}, {0})
                self.assertEqual(len(opens), 8)
                # The tiles' timers start on the tick that runs Diabolos's weapon skill, so each
                # opens on a later tick; both packets wait for the client's next datagram, the same
                # wait. That tick is within TOLERANCE_MS of retail's median, and no other is closer.
                for call in opens:
                    opened = tick_after(call[2])
                    self.assertLessEqual(abs(opened - median), TOLERANCE_MS)
                    self.assertLessEqual(abs(opened - median), TICK_MS / 2)

    def test_quicksand_fall_by_the_client(self):
        found = falls(self.rows)
        self.assertEqual(len(found), 5)
        # The server sends the character no position: the client falls once the hole opens.
        self.assertEqual([item[1] for item in found], [[]] * 5)
        timed = sorted(item[0] for item in found if item[3])
        self.assertEqual(timed, [79, 238])

        for area in HOLE_AREAS:
            with self.subTest(area=area):
                key = f"{QUICKSAND_CAVES}:area:{area}"
                calls = script_visuals({key: QUICKSAND}).get(key, ())
                self.assertNotIn("wpos", [call[0] for call in calls])
                self.assertEqual("anim:8" in [call[0] for call in calls], area in OPENING_AREAS)


if __name__ == "__main__":
    unittest.main()

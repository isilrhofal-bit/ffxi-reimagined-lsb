#!/usr/bin/env python3
"""
Offline checks of six fishing server fixes against the retail captures in snapshots/ and the
client's dialog DATs (message_offsets.json). No database: the SQL files are parsed.

What each check proves:
- The arrow damage, stamina and delay checks run Python copies of fishing_formulas.h and
  fishingutils.cpp (ArrowDamage, Stamina, CalculateDelay, CalculateMovement) over every retail
  catch, so they prove the formulas and rows fit retail, not that the compiled server sends the
  same. The compiled formulas are tested in src/test/tests/fishing_formulas_tests.cpp.
- The refusal and radius checks read the C++ source text. They prove the code says what retail
  does; nothing here runs StartFishing or LoadFishingAreas, which need a character and a database.

    python3 -I tools/mogsafe/changes/fishing_server_1216/test_fishing_server.py
"""

import json
import re
import sys
import unittest
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(HERE))

from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

import message_offsets  # noqa: E402

FORMULAS = (REPO / "src/map/utils/fishing_formulas.h").read_text()
FISHINGUTILS = (REPO / "src/map/utils/fishingutils.cpp").read_text()
FISHINGUTILS_H = (REPO / "src/map/utils/fishingutils.h").read_text()
GAME = Path.home() / ("Games/final-fantasy-xi-online/drive_c/Program Files (x86)/PlayOnline/SquareEnix/FINAL FANTASY XI")

ARROWWOOD_LOG = 688
SMALL = 0
# Two halves fit Yellow Globe's staminas (26 and 28), so no single skill_level gives them all
MIXED_STAMINA = {4403}


def sql(name):
    return SqlFile.from_file(REPO / "sql" / f"{name}.sql")


def arrow_damage(difficulty, fish_attack):
    """fishing_formulas.h ArrowDamage: retail floors before * 20."""
    return difficulty * fish_attack // 100 * 20


def lsb_arrow_damage_before(difficulty, fish_attack):
    """CalculateAttack before this change: floor(difficulty * (attack / 100) * 20)."""
    return int(difficulty * (fish_attack / 100.0) * 20.0)


def delay_move(fish, rod):
    """CalculateDelay and CalculateMovement with count 1 and no Penguin Ring."""
    if fish["size_type"] == SMALL:
        return min(15, fish["base_delay"] + rod["sm_delay_bonus"]), min(15, fish["base_move"] + rod["sm_move_bonus"])
    return min(15, fish["base_delay"] + rod["lg_delay_bonus"]), min(15, fish["base_move"] + rod["lg_move_bonus"])


class Data:
    def __init__(self):
        change = Change(HERE)
        self.catch_stats = change.load("catch_stats").records()
        self.stamina_values = change.load("stamina_values").records()
        self.refused = change.load("refused_casts").records()
        self.fish = {r["fishid"]: r for r in sql("fishing_fish").rows("fishing_fish")}
        self.rods = {r["rodid"]: r for r in sql("fishing_rod").rows("fishing_rod")}

    def attack_of(self, row):
        fish, rod = self.fish[row["item_id"]], self.rods[row["rod_id"]]
        bonus = rod["lgd_bonus_attack"] if fish["legendary"] else 0
        return fish["difficulty"], rod["fish_attack"] + bonus


DATA = Data()


class ArrowDamage(unittest.TestCase):
    """Item 1: CalculateAttack floored after * 20; retail floors before."""

    def test_the_header_floors_before_it_multiplies(self):
        self.assertIn("return static_cast<uint16_t>(difficulty * fishAttack / 100 * 20);", FORMULAS)
        self.assertIn("return formula::ArrowDamage(difficulty, rod->fishAttack + bonusAdd);", FISHINGUTILS)

    def test_retail_arrow_damage_is_the_floored_formula(self):
        fits = before = against = 0
        for row in DATA.catch_stats:
            if row["item_id"] not in DATA.fish or row["rod_id"] not in DATA.rods:
                continue
            difficulty, attack = DATA.attack_of(row)
            if arrow_damage(difficulty, attack) == row["arrow_damage"]:
                fits += row["casts"]
            else:
                # A fish whose LSB difficulty is not retail's: neither formula gives it
                self.assertNotEqual(lsb_arrow_damage_before(difficulty, attack), row["arrow_damage"], row["lens_url"])
                against += row["casts"]
            if lsb_arrow_damage_before(difficulty, attack) == row["arrow_damage"]:
                before += row["casts"]
        # Every retail value the old formula gave, the new one gives too, and far more
        self.assertGreater(fits, 17000)
        self.assertLess(before, fits / 3)
        self.assertLess(against, fits / 20)

    def test_every_retail_arrow_damage_is_a_multiple_of_twenty(self):
        for row in DATA.catch_stats:
            if row["rod_id"] == 17013:  # Goldfish Basket, a different minigame
                continue
            with self.subTest(row=row["lens_url"]):
                self.assertEqual(row["arrow_damage"] % 20, 0)


class Stamina(unittest.TestCase):
    """Item 6: CalculateStamina drew 95 to 104; retail draws 95 to 105."""

    def multipliers(self):
        by_fish = defaultdict(dict)
        for row in DATA.stamina_values:
            if row["stamina"]:
                by_fish[row["item_id"]][row["stamina"]] = row
        counts = Counter()
        for item, values in by_fish.items():
            if item in MIXED_STAMINA:
                continue
            staminas = sorted(values)
            halves = [
                h
                for h in range(1, staminas[0] // 95 + 1)
                if all(s % h == 0 and 95 <= s // h <= 105 for s in staminas)
            ]
            self.assertTrue(halves, f"{item}: no half from 95 to 105 fits {staminas}")
            half = max(halves)
            for stamina, row in values.items():
                counts[stamina // half] += row["casts"]
        return counts

    def test_retail_sends_every_multiplier_from_95_to_105(self):
        counts = self.multipliers()
        self.assertEqual(sorted(counts), list(range(95, 106)))
        total = sum(counts.values())
        for multiplier, n in counts.items():
            with self.subTest(multiplier=multiplier):
                # Uniform: each about a eleventh
                self.assertGreater(n, total / 11 * 0.85)
                self.assertLess(n, total / 11 * 1.15)

    def test_the_draw_includes_105(self):
        self.assertIn("constexpr int StaminaMultiplierMin = 95;", FORMULAS)
        self.assertIn("constexpr int StaminaMultiplierMax = 105;", FORMULAS)
        self.assertIn("xirand::GetRandomNumber(StaminaMultiplierMin, StaminaMultiplierMax + 1)", FORMULAS)
        self.assertIn("return formula::Stamina(staminaMultiplier, skill, count);", FISHINGUTILS)
        # fishing_regen_1217: each catch draws one multiplier for its stamina and its regen
        self.assertEqual(FISHINGUTILS.count("= formula::RollStaminaMultiplier();"), FISHINGUTILS.count("CalculateStamina(staminaMultiplier,"))
        self.assertNotIn("GetRandomNumber(95, 105)", FISHINGUTILS)


class ArrowwoodLog(unittest.TestCase):
    """Item 2: Arrowwood Log gave delay 14 and move 2 with Lu Shang's; retail 15 and 3."""

    def casts(self):
        return [r for r in DATA.catch_stats if r["item_id"] == ARROWWOOD_LOG and r["rod_id"] in DATA.rods]

    def test_every_zone_and_rod_retail_shows_gets_retail_delay_and_move(self):
        casts = self.casts()
        # Lu Shang's, Lu Shang's +1 and Ebisu, in eight zones (the zones are in the capture rows)
        self.assertEqual({r["rod_id"] for r in casts}, {17011, 17386, 19320})
        self.assertEqual(sum(r["casts"] for r in casts), 31)
        fish = DATA.fish[ARROWWOOD_LOG]
        for row in casts:
            with self.subTest(row=row["lens_url"]):
                self.assertEqual(delay_move(fish, DATA.rods[row["rod_id"]]), (row["arrow_delay"], row["move_frequency"]))

    def test_it_stays_a_large_catch_as_retail_senses_it(self):
        # angler_sense 1 is a large catch: retail sends it for every Arrowwood Log
        self.assertEqual({r["angler_sense"] for r in self.casts()}, {1})
        self.assertEqual(DATA.fish[ARROWWOOD_LOG]["size_type"], 1)

    def test_the_stats_retail_sends_also_fit(self):
        fish = DATA.fish[ARROWWOOD_LOG]
        for row in self.casts():
            with self.subTest(row=row["lens_url"]):
                self.assertEqual(arrow_damage(*DATA.attack_of(row)), row["arrow_damage"])
        staminas = [r["stamina"] for r in DATA.stamina_values if r["item_id"] == ARROWWOOD_LOG]
        half = (fish["skill_level"] + 36) // 2
        self.assertTrue(all(s % half == 0 and 95 <= s // half <= 105 for s in staminas))


class TooSoon(unittest.TestCase):
    """Item 3: a cast too soon got the zone's "can't fish at the moment"; retail 0x053 message 38."""

    def test_retail_refuses_with_system_message_38(self):
        self.assertEqual(len(DATA.refused), 876)
        self.assertEqual({r["message"] for r in DATA.refused}, {38})

    def test_the_server_sends_wait_longer(self):
        enum = (REPO / "src/map/enums/msg_std.h").read_text()
        self.assertRegex(enum, r"\bWaitLonger\s+= 38,")
        branch = FISHINGUTILS[FISHINGUTILS.index("if (PChar->nextFishTime > vanaTime)") :]
        branch = branch[: branch.index("return;")]
        self.assertIn("GP_SERV_COMMAND_SYSTEMMES>(0, 0, MsgStd::WaitLonger)", branch)
        self.assertNotIn("FISHMESSAGEOFFSET_CANNOTFISH_MOMENT", branch)


class Radius(unittest.TestCase):
    """Item 4: LoadFishingAreas read bound_radius (smallint) as uint8."""

    def test_the_radius_is_read_and_kept_as_uint16(self):
        self.assertIn('fishingArea->radius     = rset->get<uint16>("bound_radius");', FISHINGUTILS)
        self.assertRegex(FISHINGUTILS_H, r"\n\s+uint16\s+radius;")
        self.assertIn("auto isInsideCylinder(areavector_t center, areavector_t p, uint16 radius", FISHINGUTILS_H)

    def test_every_narrow_read_still_holds_the_values_the_sql_has(self):
        # The same kind of read on other columns: a value too wide for its type would throw at load
        widths = {"uint8": 0xFF, "uint16": 0xFFFF}
        reads = re.findall(r'rset->get<(uint8|uint16)>\("(\w+)"\)', FISHINGUTILS)
        tables = ["fishing_area", "fishing_fish", "fishing_mob", "fishing_rod", "fishing_bait", "fishing_bait_affinity", "fishing_group", "fishing_catch"]
        checked = 0
        for table in tables:
            for row in sql(table).rows(table):
                for kind, column in reads:
                    if column in row.columns and isinstance(row[column], int):
                        checked += 1
                        self.assertLessEqual(row[column], widths[kind], (table, column, row[column]))
        self.assertGreater(checked, 5000)


class MessageOffsets(unittest.TestCase):
    """Item 5: zones that fish without FISHING_MESSAGE_OFFSET send message ids from 0."""

    ROWS = json.loads((HERE / "message_offsets.json").read_text())

    def ids(self, name):
        return message_offsets.ids_offset(REPO / "scripts/zones" / name / "IDs.lua")

    def test_every_zone_with_the_dat_block_has_its_offset(self):
        self.assertEqual(len(self.ROWS), 188)
        for row in self.ROWS:
            with self.subTest(zone=row["name"]):
                self.assertEqual(self.ids(row["name"]), row["offset"])

    def test_every_zone_with_a_fishing_area_has_an_offset(self):
        zones = {int(z) for z in re.findall(r"INSERT INTO `fishing_area` VALUES \((\d+),", (REPO / "sql/fishing_area.sql").read_text())}
        listed = {r["zone"] for r in self.ROWS}
        self.assertTrue(zones <= listed, sorted(zones - listed))

    def test_the_adoulin_zones_of_the_report(self):
        offsets = {r["name"]: r["offset"] for r in self.ROWS}
        self.assertEqual(offsets["Yahse_Hunting_Grounds"], 7073)
        self.assertEqual(offsets["Ceizak_Battlegrounds"], 7073)
        self.assertEqual(offsets["Foret_de_Hennetiel"], 7073)

    @unittest.skipUnless(GAME.exists(), "the game folder is not on this machine")
    def test_the_dats_still_give_these_offsets(self):
        self.assertEqual(message_offsets.read(GAME), self.ROWS)


if __name__ == "__main__":
    unittest.main()

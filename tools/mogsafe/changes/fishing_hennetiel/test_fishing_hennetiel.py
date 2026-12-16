#!/usr/bin/env python3
"""
Offline checks of Foret de Hennetiel's (zone 262) fishing rows against the retail casts in
snapshots/casts.json and snapshots/hooked_mobs.json. No database: the SQL files are parsed.

The area test and the stat formulas below are Python copies of src/map/utils/fishingutils.cpp
(GetFishingArea, isInsideCylinder, CalculateStamina, CalculateDelay, CalculateMovement), so
they prove the rows fit those copies, not that the compiled server behaves the same.

    python3 -I tools/mogsafe/changes/fishing_hennetiel/test_fishing_hennetiel.py
"""

import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

ZONE = 262
FORK_GROUPS = range(4000, 5000)
SMALL = 0

# The spot of the bug report, where retail also refuses fishing (tested by the user on 2026-12-10)
REPORTED_SPOT = (439.4, 0.0, -276.4)

# Existing rows whose delay and move LSB computes differently from retail: none since
# fishing_server_1216 gave Arrowwood Log base delay 14 and move 3.
KNOWN_DELAY_MOVE_DIFFERENCES = set()


def sql(name):
    return SqlFile.from_file(REPO / "sql" / f"{name}.sql")


def inside_cylinder(center, radius, height, p):
    """isInsideCylinder: halfHeight is uint8 height / 2, then a circle test on x and z."""
    half_height = height // 2
    if p[1] < center[1] - half_height or p[1] > center[1] + half_height:
        return False
    dx = abs(p[0] - center[0])
    dz = abs(p[2] - center[2])
    if dx > radius or dz > radius:
        return False
    if dx + dz <= radius:
        return True
    return dx * dx + dz * dz <= radius * radius


def fishing_area(areas, p):
    """GetFishingArea: the first area by areaid that contains p, or None."""
    for area in sorted(areas, key=lambda a: a["areaid"]):
        if area["bound_type"] == 0:
            return area
        center = (area["center_x"], area["center_y"], area["center_z"])
        # LoadFishingAreas reads bound_radius as uint16 (fishing_server_1216)
        radius = area["bound_radius"]
        if area["bound_type"] == 1 and inside_cylinder(center, radius, area["bound_height"], p):
            return area
        if area["bound_type"] == 2:
            raise AssertionError("polygon areas are not mirrored here")
    return None


# Retail sends multipliers 95 to 105 inclusive: 105 appears in 19 of these casts (for example
# Malicious Perch 5250 = 105 * 50). CalculateStamina draws the same range since
# fishing_server_1216 (fishing_formulas.h RollStaminaMultiplier).
RETAIL_MULTIPLIERS = range(95, 106)
_FORMULAS = (REPO / "src/map/utils/fishing_formulas.h").read_text()
LSB_MULTIPLIERS = range(
    int(re.search(r"StaminaMultiplierMin = (\d+);", _FORMULAS)[1]),
    int(re.search(r"StaminaMultiplierMax = (\d+);", _FORMULAS)[1]) + 1,
)


def stamina_fits(skill, stamina, multipliers=RETAIL_MULTIPLIERS):
    """
    CalculateStamina with count 1: multiplier * ((skill + 36) / 2), integer division, so the
    stamina is an exact multiple of half and the quotient is the multiplier drawn.
    """
    half = (skill + 36) // 2
    return stamina % half == 0 and stamina // half in multipliers


def delay_move(base_delay, base_move, size_type, rod):
    """CalculateDelay and CalculateMovement with count 1 and no Penguin Ring."""
    if size_type == SMALL:
        return min(15, base_delay + rod["sm_delay_bonus"]), min(15, base_move + rod["sm_move_bonus"])
    return min(15, base_delay + rod["lg_delay_bonus"]), min(15, base_move + rod["lg_move_bonus"])


def retail_attack(difficulty, rod):
    """
    The arrow damage retail sent: floor(difficulty * fish_attack / 100) * 20, as CalculateAttack
    computes it since fishing_server_1216 (fishing_formulas.h ArrowDamage).
    """
    return (difficulty * rod["fish_attack"] // 100) * 20


class Data:
    def __init__(self):
        change = Change(HERE)
        self.casts = change.load("casts").records()
        self.hooked_mobs = change.load("hooked_mobs").records()
        self.areas = [
            {column: r[column] for column in r.columns}
            for r in sql("fishing_area").find("fishing_area", zoneid=ZONE)
        ]
        self.catch = {
            r["areaid"]: r["groupid"] for r in sql("fishing_catch").find("fishing_catch", zoneid=ZONE)
        }
        self.groups = {}
        for r in sql("fishing_group").rows("fishing_group"):
            self.groups.setdefault(r["groupid"], {})[r["fishid"]] = r["rarity"]
        self.fish = {r["fishid"]: r for r in sql("fishing_fish").rows("fishing_fish")}
        self.affinity = {
            (r["baitid"], r["fishid"]): r["power"]
            for r in sql("fishing_bait_affinity").rows("fishing_bait_affinity")
        }
        self.baits = {r["baitid"] for r in sql("fishing_bait").rows("fishing_bait")}
        self.rods = {r["rodid"]: r for r in sql("fishing_rod").rows("fishing_rod")}
        self.mobs = {r["mobid"]: r for r in sql("fishing_mob").find("fishing_mob", zoneid=ZONE)}

    def area_of(self, cast):
        return fishing_area(self.areas, (cast["x"], cast["y"], cast["z"]))

    def mob_of(self, cast):
        """The monster a cast hooked: monster_id, or the mob that appeared before the next cast."""
        if cast["monster_id"] is not None:
            return cast["monster_id"]
        later = [c["idx"] for c in self.casts if c["capture_id"] == cast["capture_id"] and c["idx"] > cast["idx"]]
        end = min(later, default=float("inf"))
        seen = [
            m["entity_id"]
            for m in self.hooked_mobs
            if m["capture_id"] == cast["capture_id"] and cast["idx"] < m["idx"] < end
        ]
        return seen[0] if len(seen) == 1 else None


DATA = Data()


class Areas(unittest.TestCase):
    def test_every_retail_cast_is_inside_an_area(self):
        self.assertEqual(len(DATA.casts), 135)
        for cast in DATA.casts:
            with self.subTest(cast=cast["lens_url"]):
                self.assertIsNotNone(DATA.area_of(cast))

    def test_reported_spot_is_outside_every_area(self):
        self.assertIsNone(fishing_area(DATA.areas, REPORTED_SPOT))

    def test_areas_fit_the_types_the_server_reads(self):
        for area in DATA.areas:
            with self.subTest(area=area["areaid"]):
                self.assertLess(area["areaid"], 256)  # fishing_catch.areaid is tinyint
                self.assertLess(area["bound_radius"], 65536)  # read as uint16
                self.assertLess(area["bound_height"], 256)

    def test_catch_groups_are_in_the_fork_block(self):
        for areaid, group in DATA.catch.items():
            with self.subTest(area=areaid):
                self.assertIn(group, FORK_GROUPS)
                self.assertIn(areaid, {a["areaid"] for a in DATA.areas})
                self.assertIn(group, DATA.groups)
        # Every fork group is some zone's catch group (other zones' are in fishing_zones_1216)
        fork_groups = {g for g in DATA.groups if g in FORK_GROUPS}
        used = {r["groupid"] for r in sql("fishing_catch").rows("fishing_catch")}
        self.assertEqual(fork_groups - used, set())
        self.assertEqual(set(DATA.catch.values()), {4000, 4001, 4002})


class Catches(unittest.TestCase):
    def test_every_retail_catch_is_in_its_area_group_and_can_bite(self):
        caught = [c for c in DATA.casts if c["item_id"] is not None]
        self.assertEqual(len(caught), 37)
        for cast in caught:
            with self.subTest(cast=cast["lens_url"]):
                area = DATA.area_of(cast)
                group = DATA.catch.get(area["areaid"])
                self.assertIsNotNone(group, f"area {area['areaid']} has no catch group")
                self.assertIn(cast["item_id"], DATA.groups[group])
                fish = DATA.fish[cast["item_id"]]
                # LoadFishItems: disabled = 0 AND ranking < 99
                self.assertEqual(fish["disabled"], 0)
                self.assertLess(fish["ranking"], 99)
                self.assertIn(cast["bait_id"], DATA.baits)
                self.assertEqual(fish["item"], 1 if cast["hook"] == "item" else 0)
                if not fish["item"]:
                    # GetFishPool keeps a fish only with an affinity for the equipped bait
                    self.assertIn((cast["bait_id"], cast["item_id"]), DATA.affinity)
                    self.assertEqual(fish["size_type"], 0 if cast["hook"] == "small fish" else 1)

    def test_catch_stats_reproduce_retail(self):
        for cast in [c for c in DATA.casts if c["item_id"] is not None]:
            with self.subTest(cast=cast["lens_url"]):
                fish = DATA.fish[cast["item_id"]]
                rod = DATA.rods[cast["rod_id"]]
                self.assertTrue(
                    stamina_fits(fish["skill_level"], cast["stamina"]),
                    (fish["skill_level"], cast["stamina"]),
                )
                self.assertEqual(retail_attack(fish["difficulty"], rod), cast["arrow_damage"])
                if cast["item_id"] in KNOWN_DELAY_MOVE_DIFFERENCES:
                    continue
                self.assertEqual(
                    delay_move(fish["base_delay"], fish["base_move"], fish["size_type"], rod),
                    (cast["arrow_delay"], cast["move_frequency"]),
                )


class Monsters(unittest.TestCase):
    def test_every_monster_hook_has_a_fishing_mob_row(self):
        hooks = [c for c in DATA.casts if c["hook"] == "monster"]
        self.assertEqual(len(hooks), 19)
        named = 0
        for cast in hooks:
            with self.subTest(cast=cast["lens_url"]):
                area = DATA.area_of(cast)
                rod = DATA.rods[cast["rod_id"]]
                fits = []
                for mob in DATA.mobs.values():
                    if (
                        mob["disabled"] == 0
                        and mob["nm"] == 0
                        and mob["areaid"] in (0, area["areaid"])
                        and stamina_fits(mob["level"], cast["stamina"])
                        and retail_attack(mob["difficulty"], rod) == cast["arrow_damage"]
                        and delay_move(mob["base_delay"], mob["base_move"], 1, rod)
                        == (cast["arrow_delay"], cast["move_frequency"])
                    ):
                        fits.append(mob["mobid"])
                self.assertTrue(fits, "no fishing_mob row gives these stats")
                mobid = DATA.mob_of(cast)
                if mobid is not None:
                    named += 1
                    self.assertIn(mobid, fits)
        self.assertEqual(named, 7)


class Stamina(unittest.TestCase):
    def test_retail_draws_105_and_lsb_does_too(self):
        # Retail sent multiplier 105, which LSB draws since fishing_server_1216
        caught = [c for c in DATA.casts if c["item_id"] is not None]
        multipliers = {
            c["stamina"] // ((DATA.fish[c["item_id"]]["skill_level"] + 36) // 2) for c in caught
        }
        self.assertIn(105, multipliers)
        self.assertIn(105, LSB_MULTIPLIERS)


class Flags(unittest.TestCase):
    # FISHFLAG_SHELLFISH (fishingutils.h). CalculateHookChance adds 50 when the bait has
    # BAITFLAG_SHELLFISH_AFFINITY (Robber Rig) and the fish has this flag. LSB sets it on
    # shellfish and crustaceans: Istiridye, Vongola Clam and Gold Lobster have flags 1.
    SHELLFISH = 0x01
    BAITFLAG_SHELLFISH_AFFINITY = 0x40
    NEW_FISH = {
        5949: 5456,  # Mussel, a bivalve like Istiridye
        5960: 4383,  # Ulbukan Lobster, like Gold Lobster
        5951: None,  # Bloodblotch
        5952: None,  # Ruddy Seema
        5959: None,  # Dragonfish
        5995: None,  # Malicious Perch
    }

    def test_new_fish_flags_match_their_kind(self):
        for fishid, like in self.NEW_FISH.items():
            with self.subTest(fish=DATA.fish[fishid]["name"]):
                expected = DATA.fish[like]["flags"] if like else 0
                self.assertEqual(DATA.fish[fishid]["flags"], expected)
        for like in (5456, 5131, 4383):
            self.assertEqual(DATA.fish[like]["flags"] & self.SHELLFISH, self.SHELLFISH)

    def test_mussel_gets_the_robber_rig_bonus(self):
        bait = sql("fishing_bait").find_one("fishing_bait", baitid=17002)
        self.assertTrue(bait["flags"] & self.BAITFLAG_SHELLFISH_AFFINITY)
        self.assertTrue(DATA.fish[5949]["flags"] & self.SHELLFISH)
        self.assertIn((17002, 5949), DATA.affinity)


class Messages(unittest.TestCase):
    def test_fishing_message_offset_is_the_current_dat_id(self):
        text = (REPO / "scripts/zones/Foret_de_Hennetiel/IDs.lua").read_text()
        # ROM9/5/107.DAT #7073 is "You can't fish here." in the 2026-11 client
        self.assertRegex(text, re.compile(r"^\s+FISHING_MESSAGE_OFFSET\s+= 7073,", re.M))


if __name__ == "__main__":
    unittest.main()

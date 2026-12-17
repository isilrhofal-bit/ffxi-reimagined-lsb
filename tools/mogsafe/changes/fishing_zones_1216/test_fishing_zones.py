#!/usr/bin/env python3
"""
Offline checks of the fishing rows for seven zones against the retail casts in snapshots/.
No database: the SQL files are parsed.

The area test and the stat formulas below are Python copies of src/map/utils/fishingutils.cpp
(GetFishingArea, isInsideCylinder, CalculateDelay, CalculateMovement) and fishing_formulas.h
(Stamina, ArrowDamage), so they prove the rows fit those copies, not that the compiled server
behaves the same. The compiled formulas are tested in src/test/tests/fishing_formulas_tests.cpp.

    python3 -I tools/mogsafe/changes/fishing_zones_1216/test_fishing_zones.py
"""

import re
import statistics
import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

FORK_GROUPS = range(4000, 5000)
SMALL = 0
RETAIL_MULTIPLIERS = range(95, 106)

DYNAMIS_BUBURIMU = 40
ILRUSI_ATOLL = 55
VUNKERL_INLET_S = 83
EVERBLOOM_HOLLOW = 86
BEAUCEDINE_GLACIER_S = 136
ESCHA_ZITAH = 288
REISENJIMA = 291

# Zones that get areas, and the groups their areas catch from
WITH_AREAS = {VUNKERL_INLET_S, EVERBLOOM_HOLLOW, ESCHA_ZITAH, REISENJIMA}
GROUPS = {
    REISENJIMA: {1: 4003},
    ESCHA_ZITAH: {1: 4004, 2: 4005},
    VUNKERL_INLET_S: {1: 4006, 2: 4007, 3: 4008, 4: 4009},
    EVERBLOOM_HOLLOW: {1: 4010, 2: 4011},  # area 3 had only a monster bite
}

# Zones left without areas, and why (see the change's commit message)
WITHOUT_AREAS = {
    # One cast, no bite, in a 2025 client whose message 7069 is "You can't fish here." or
    # "...without a rod": either way retail refused it, so no spot is shown.
    DYNAMIS_BUBURIMU,
    # Only monsters bit, during the assault Desperately Seeking Cephalopods, which LSB does not
    # script; the monsters are instance mobs, which fishingutils cannot hook.
    ILRUSI_ATOLL,
}
# Beaucedine Glacier [S] gets its three spots in fishing_keyitems_1217: every catch there is a
# quest key item (Lance Fish, Paladin Lobster, Scutum Crab), which LSB fishing can give since then.

# Everbloom Hollow casts in 9DVR_pHBWBGL (2020 client) at (-154,-167): no bite, and message
# 7053 can be "You can't fish here." or "You didn't catch anything." in that client, so the spot
# gets no area.
UNSHOWN_SPOT = (-154.3, -166.6)

# Rows that existed before this change and whose delay or move retail shows differently, with
# the rod and ring the capture had. They are shared with other zones and left as they are.
KNOWN_DELAY_MOVE_DIFFERENCES = set()

# Gigant Octopus stays disabled (ranking 99). Its one retail cast fit none of its row's skill,
# difficulty, delay or move; fishing_data_1217 found it a legendary catch and rewrote skill, delay
# and move from that cast, so the cast fits the row now.
GIGANT_OCTOPUS = 5475

# Fish rows this change enabled (ranking 99 to a value) or added, and the kind of fish whose
# flags they take: None for fish whose kind has flags 0 in LSB
NEW_OR_ENABLED = {
    5466: 5456,  # Trumpet Shell, a shell like Istiridye; retail caught all 11 with Robber Rig
    5472: None,  # Garpike
    5473: None,  # Bastore Sweeper
    6613: 4290,  # Hoptoad, a toad like Elshimo Frog
    9077: None,  # Duskcrawler
}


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
        if area["bound_type"] == 1 and inside_cylinder(center, area["bound_radius"], area["bound_height"], p):
            return area
        if area["bound_type"] == 2:
            raise AssertionError("polygon areas are not mirrored here")
    return None


def half(skill):
    return (skill + 36) // 2


def stamina_fits(skill, stamina):
    """Stamina with count 1: an exact multiple of half, the quotient the multiplier drawn."""
    return stamina % half(skill) == 0 and stamina // half(skill) in RETAIL_MULTIPLIERS


def arrow_damage(difficulty, fish_attack):
    """fishing_formulas.h ArrowDamage."""
    return difficulty * fish_attack // 100 * 20


def delay_move(base_delay, base_move, size_type, rod, ring):
    """CalculateDelay and CalculateMovement with count 1; ring is the Penguin Ring's +2."""
    extra = 2 if ring else 0
    if size_type == SMALL:
        bonus = (rod["sm_delay_bonus"], rod["sm_move_bonus"])
    else:
        bonus = (rod["lg_delay_bonus"], rod["lg_move_bonus"])
    return min(15, base_delay + bonus[0] + extra), min(15, base_move + bonus[1] + extra)


class Data:
    def __init__(self):
        change = Change(HERE)
        self.casts = change.load("casts").records()
        self.messages = change.load("catch_messages").records()
        self.hooked_mobs = change.load("hooked_mobs").records()
        self.ring = {(r["capture_id"], r["idx"]) for r in change.load("penguin_ring").records()}
        self.areas = {}
        for r in sql("fishing_area").rows("fishing_area"):
            self.areas.setdefault(r["zoneid"], []).append({c: r[c] for c in r.columns})
        self.catch = {(r["zoneid"], r["areaid"]): r["groupid"] for r in sql("fishing_catch").rows("fishing_catch")}
        self.groups = {}
        for r in sql("fishing_group").rows("fishing_group"):
            self.groups.setdefault(r["groupid"], {})[r["fishid"]] = r["rarity"]
        self.fish = {r["fishid"]: r for r in sql("fishing_fish").rows("fishing_fish")}
        self.affinity = {(r["baitid"], r["fishid"]) for r in sql("fishing_bait_affinity").rows("fishing_bait_affinity")}
        self.baits = {r["baitid"] for r in sql("fishing_bait").rows("fishing_bait")}
        self.rods = {r["rodid"]: r for r in sql("fishing_rod").rows("fishing_rod")}
        self.mobs = {r["mobid"]: r for r in sql("fishing_mob").rows("fishing_mob")}

    def zone(self, zone):
        return [c for c in self.casts if c["zone_id"] == zone]

    def area_of(self, cast):
        return fishing_area(self.areas.get(cast["zone_id"], []), (cast["x"], cast["y"], cast["z"]))

    def next_cast(self, cast):
        later = [c["idx"] for c in self.casts if c["capture_id"] == cast["capture_id"] and c["idx"] > cast["idx"]]
        return min(later, default=float("inf"))

    def caught(self, cast):
        """
        What the casting character caught: item_id, or in Everbloom Hollow the zone's catch
        message (0x027 7318) to the casting character before the next cast. The casting
        character is the name hash most catch messages in the capture carry; other anglers'
        catches in the same capture have another.
        """
        if cast["item_id"] is not None:
            return cast["item_id"]
        if cast["zone_id"] != EVERBLOOM_HOLLOW or cast["outcome"] != "caught":
            return None
        own = Counter(m["who"] for m in self.messages if m["capture_id"] == cast["capture_id"]).most_common(1)[0][0]
        end = self.next_cast(cast)
        found = [
            m["item"]
            for m in self.messages
            if m["capture_id"] == cast["capture_id"] and cast["idx"] < m["idx"] < end and m["who"] == own
        ]
        assert len(found) == 1, (cast["lens_url"], found)
        return found[0]

    def bite(self, cast):
        """
        The cast that bit: a minigame row Mogsafe holds no cast for (hook empty) belongs to the
        last cast before it in the capture that had a bite.
        """
        if cast["hook"] is not None:
            return cast
        earlier = [
            c
            for c in self.casts
            if c["capture_id"] == cast["capture_id"] and c["idx"] < cast["idx"] and c["hook"] is not None
        ]
        if not earlier:
            return cast
        bite = max(earlier, key=lambda c: c["idx"])
        assert bite["stamina"] == cast["stamina"], cast["lens_url"]
        return bite

    def mob_of(self, cast):
        """The monster a cast hooked: monster_id, or the mob first named before the next cast."""
        if cast["monster_id"] is not None:
            return cast["monster_id"]
        end = self.next_cast(cast)
        seen = [
            m["entity_id"]
            for m in self.hooked_mobs
            if m["capture_id"] == cast["capture_id"] and cast["idx"] < m["idx"] < end
        ]
        return seen[0] if len(seen) == 1 else None


DATA = Data()


def catches():
    out = []
    for zone in WITH_AREAS:
        for cast in DATA.zone(zone):
            item = DATA.caught(cast)
            if item is not None:
                out.append((cast, item))
    return out


class Areas(unittest.TestCase):
    def test_every_retail_cast_is_inside_an_area(self):
        for zone in WITH_AREAS:
            for cast in DATA.zone(zone):
                with self.subTest(cast=cast["lens_url"]):
                    if (round(cast["x"], 1), round(cast["z"], 1)) == UNSHOWN_SPOT or cast["capture_id"] == "9DVR_pHBWBGL":
                        self.assertEqual(cast["outcome"], "nothing")
                        self.assertIsNone(DATA.area_of(cast))
                        continue
                    self.assertIsNotNone(DATA.area_of(cast))

    def test_the_casts_per_zone(self):
        counts = Counter(c["zone_id"] for c in DATA.casts)
        self.assertEqual(
            counts,
            {VUNKERL_INLET_S: 98, EVERBLOOM_HOLLOW: 27, ESCHA_ZITAH: 155, REISENJIMA: 20, ILRUSI_ATOLL: 9,
             BEAUCEDINE_GLACIER_S: 11, DYNAMIS_BUBURIMU: 1},
        )

    def test_zones_without_evidence_of_a_catchable_spot_get_no_area(self):
        for zone in WITHOUT_AREAS:
            with self.subTest(zone=zone):
                self.assertNotIn(zone, DATA.areas)

    def test_areas_fit_the_types_the_server_reads_and_do_not_overlap(self):
        for zone in WITH_AREAS:
            areas = DATA.areas[zone]
            for area in areas:
                with self.subTest(zone=zone, area=area["areaid"]):
                    self.assertEqual(area["bound_type"], 1)
                    self.assertLess(area["areaid"], 256)
                    self.assertLess(area["bound_height"], 256)
                    for other in areas:
                        if other is not area:
                            dx = area["center_x"] - other["center_x"]
                            dz = area["center_z"] - other["center_z"]
                            self.assertGreater((dx * dx + dz * dz) ** 0.5, area["bound_radius"] + other["bound_radius"])

    def test_catch_groups_are_the_fork_blocks_listed(self):
        for zone, groups in GROUPS.items():
            for areaid, group in groups.items():
                with self.subTest(zone=zone, area=areaid):
                    self.assertEqual(DATA.catch[(zone, areaid)], group)
                    self.assertIn(group, FORK_GROUPS)
                    self.assertIn(group, DATA.groups)
            self.assertEqual({a for z, a in DATA.catch if z == zone}, set(groups))
        fork = (REPO / "FORK.md").read_text()
        self.assertIn("Vunkerl Inlet [S], Everbloom Hollow, Escha - Zi'Tah and Reisenjima 4003 to 4011", fork)


class Catches(unittest.TestCase):
    def test_the_catches_found(self):
        self.assertEqual(
            Counter(DATA.caught(c) is not None and c["zone_id"] for c, _ in catches()),
            {VUNKERL_INLET_S: 43, EVERBLOOM_HOLLOW: 11, ESCHA_ZITAH: 45, REISENJIMA: 15},
        )

    def test_every_retail_catch_is_in_its_area_group_and_can_bite(self):
        for cast, item in catches():
            with self.subTest(cast=cast["lens_url"], item=item):
                if item == GIGANT_OCTOPUS:
                    continue
                area = DATA.area_of(cast)
                group = DATA.catch[(cast["zone_id"], area["areaid"])]
                self.assertIn(item, DATA.groups[group])
                fish = DATA.fish[item]
                # LoadFishItems: disabled = 0 AND ranking < 99
                self.assertEqual(fish["disabled"], 0)
                self.assertLess(fish["ranking"], 99)
                bite = DATA.bite(cast)
                if bite["bait_id"] is None:
                    continue
                self.assertIn(bite["bait_id"], DATA.baits)
                self.assertEqual(fish["item"], 1 if bite["hook"] == "item" else 0)
                if not fish["item"]:
                    # GetFishPool keeps a fish only with an affinity for the equipped bait
                    self.assertIn((bite["bait_id"], item), DATA.affinity)
                    self.assertEqual(fish["size_type"], 0 if bite["hook"] == "small fish" else 1)

    def test_groups_hold_only_what_retail_caught_there(self):
        caught = {}
        for cast, item in catches():
            area = DATA.area_of(cast)
            caught.setdefault((cast["zone_id"], area["areaid"]), set()).add(item)
        for zone, groups in GROUPS.items():
            for areaid, group in groups.items():
                with self.subTest(zone=zone, area=areaid):
                    self.assertEqual(set(DATA.groups[group]), caught[(zone, areaid)] - {GIGANT_OCTOPUS})

    def test_catch_stats_reproduce_retail(self):
        checked = 0
        for cast, item in catches():
            if item == GIGANT_OCTOPUS:
                continue
            bite = DATA.bite(cast)
            if bite["rod_id"] is None:
                continue
            with self.subTest(cast=cast["lens_url"], item=item):
                fish = DATA.fish[item]
                rod = DATA.rods[bite["rod_id"]]
                self.assertTrue(stamina_fits(fish["skill_level"], bite["stamina"]), (fish["skill_level"], bite["stamina"]))
                bonus = rod["lgd_bonus_attack"] if fish["legendary"] else 0
                self.assertEqual(arrow_damage(fish["difficulty"], rod["fish_attack"] + bonus), bite["arrow_damage"])
                if item not in KNOWN_DELAY_MOVE_DIFFERENCES:
                    ring = (bite["capture_id"], bite["idx"]) in DATA.ring
                    self.assertEqual(
                        delay_move(fish["base_delay"], fish["base_move"], fish["size_type"], rod, ring),
                        (bite["arrow_delay"], bite["move_frequency"]),
                    )
                checked += 1
        # 114 catches: less Gigant Octopus, and 3 minigame rows from before the capture's first
        # equipment packet, which have no rod
        self.assertEqual(checked, 110)

    def test_gigant_octopus_stays_disabled_and_its_cast_fits_its_row(self):
        cast = next(c for c, item in catches() if item == GIGANT_OCTOPUS)
        fish = DATA.fish[GIGANT_OCTOPUS]
        rod = DATA.rods[cast["rod_id"]]
        self.assertEqual(fish["ranking"], 99)
        self.assertEqual(fish["legendary"], 1)
        self.assertTrue(stamina_fits(fish["skill_level"], cast["stamina"]))
        self.assertEqual(arrow_damage(fish["difficulty"], rod["fish_attack"] + rod["lgd_bonus_attack"]), cast["arrow_damage"])
        self.assertEqual(delay_move(fish["base_delay"], fish["base_move"], fish["size_type"], rod, False),
                         (cast["arrow_delay"], cast["move_frequency"]))


class NewRows(unittest.TestCase):
    def test_skill_is_the_exact_divisor_of_every_stamina(self):
        for item in NEW_OR_ENABLED:
            staminas = {DATA.bite(c)["stamina"] for c, i in catches() if i == item}
            with self.subTest(fish=DATA.fish[item]["name"]):
                self.assertTrue(staminas)
                h = half(DATA.fish[item]["skill_level"])
                for stamina in staminas:
                    self.assertEqual(stamina % h, 0)
                    self.assertIn(stamina // h, RETAIL_MULTIPLIERS)
                # No other half fits every stamina
                others = [
                    k
                    for k in range(1, min(staminas) // 95 + 1)
                    if k != h and all(s % k == 0 and s // k in RETAIL_MULTIPLIERS for s in staminas)
                ]
                self.assertEqual(others, [])

    def test_flags_match_their_kind(self):
        for fishid, like in NEW_OR_ENABLED.items():
            with self.subTest(fish=DATA.fish[fishid]["name"]):
                expected = DATA.fish[like]["flags"] if like else 0
                self.assertEqual(DATA.fish[fishid]["flags"], expected)

    def test_ranking_is_the_median_of_the_five_nearest_fish(self):
        # Assumed: retail does not show a fish's ranking (its line strength against the rod)
        loaded = [
            f
            for f in DATA.fish.values()
            if f["ranking"] < 99 and f["disabled"] == 0 and f["item"] == 0 and f["legendary"] == 0
            and f["fishid"] not in NEW_OR_ENABLED
        ]
        for fishid in NEW_OR_ENABLED:
            fish = DATA.fish[fishid]
            near = [f for f in sorted(loaded, key=lambda f: abs(f["skill_level"] - fish["skill_level"])) if f["size_type"] == fish["size_type"]][:5]
            with self.subTest(fish=fish["name"]):
                self.assertEqual(fish["ranking"], statistics.median_low([f["ranking"] for f in near]))


class Monsters(unittest.TestCase):
    def hooks(self):
        out = []
        for zone in (VUNKERL_INLET_S, ESCHA_ZITAH, REISENJIMA, EVERBLOOM_HOLLOW):
            for cast in DATA.zone(zone):
                if cast["hook"] == "monster" or cast["outcome"] == "monster":
                    out.append(cast)
        return out

    def fits(self, cast, mob):
        rod = DATA.rods[cast["rod_id"]]
        ring = (cast["capture_id"], cast["idx"]) in DATA.ring
        return (
            stamina_fits(mob["level"], cast["stamina"])
            and arrow_damage(mob["difficulty"], rod["fish_attack"]) == cast["arrow_damage"]
            and delay_move(mob["base_delay"], mob["base_move"], 1, rod, ring) == (cast["arrow_delay"], cast["move_frequency"])
        )

    def test_every_named_monster_has_a_row_that_gives_its_stats(self):
        named = Counter()
        for cast in self.hooks():
            mobid = DATA.mob_of(cast)
            if mobid is None or cast["zone_id"] not in (VUNKERL_INLET_S, REISENJIMA):
                continue
            with self.subTest(cast=cast["lens_url"]):
                mob = DATA.mobs[mobid]
                self.assertEqual(mob["zoneid"], cast["zone_id"])
                self.assertEqual((mob["disabled"], mob["nm"], mob["areaid"]), (0, 0, 0))
                self.assertTrue(self.fits(cast, mob))
                named[mobid] += 1
        self.assertEqual(set(named), {17117185, 17117186, 17969153, 17969156})

    def test_mob_rows_are_spawns_the_zone_data_enables(self):
        files = {VUNKERL_INLET_S: "vunkerl_inlet_s", REISENJIMA: "reisenjima"}
        for mobid, mob in DATA.mobs.items():
            if mob["zoneid"] not in files:
                continue
            text = (REPO / "data/zones" / files[mob["zoneid"]] / "mobs.yaml").read_text()
            with self.subTest(mob=mobid):
                # A spawn without a template is disabled (src/map/data/datasets/zones/mobs/yaml.h)
                self.assertRegex(text, re.compile(rf"^  {mobid}:\n    template: ", re.M))

    def test_escha_zitah_monsters_are_disabled_spawns_and_get_no_rows(self):
        text = (REPO / "data/zones/escha_zitah/mobs.yaml").read_text()
        for mobid in (17956865, 17956866, 17956867, 17956868):
            with self.subTest(mob=mobid):
                self.assertRegex(text, re.compile(rf"^  {mobid}:\n    script: ", re.M))
                self.assertNotIn(mobid, DATA.mobs)


class KeyItemCatches(unittest.TestCase):
    """Beaucedine Glacier [S]: what retail gives at its three spots (rows in fishing_keyitems_1217)."""

    SPOTS = {(-96, -366): 1182, (24, -86): 1181, (264, 234): 1183}

    def test_each_spot_has_its_own_area_whose_row_gives_its_key_item(self):
        self.assertEqual(len(DATA.areas.get(BEAUCEDINE_GLACIER_S, [])), len(self.SPOTS))
        rows = list(sql("fishing_keyitem").rows("fishing_keyitem"))
        for cast in DATA.zone(BEAUCEDINE_GLACIER_S):
            spot = min(self.SPOTS, key=lambda s: (s[0] - cast["x"]) ** 2 + (s[1] - cast["z"]) ** 2)
            with self.subTest(cast=cast["lens_url"]):
                area = DATA.area_of(cast)
                self.assertIsNotNone(area)
                given = {r["keyitem"] for r in rows if r["zoneid"] == BEAUCEDINE_GLACIER_S and r["areaid"] == area["areaid"]}
                self.assertEqual(given, {self.SPOTS[spot]})

    def test_each_spot_gives_one_key_item_of_songbirds_in_a_snowstorm(self):
        seen = {}
        for cast in DATA.zone(BEAUCEDINE_GLACIER_S):
            if cast["outcome"] != "caught":
                continue
            end = DATA.next_cast(cast)
            items = {m["item"] for m in DATA.messages if m["capture_id"] == cast["capture_id"] and cast["idx"] < m["idx"] < end}
            spot = min(self.SPOTS, key=lambda s: (s[0] - cast["x"]) ** 2 + (s[1] - cast["z"]) ** 2)
            seen.setdefault(spot, set()).update(items)
            self.assertEqual(cast["bait_id"], 17010)  # Goliath Worm, from the quest's Rocky Perch
        self.assertEqual(seen, {spot: {ki} for spot, ki in self.SPOTS.items()})
        enum = (REPO / "data/enums/key_item.yaml").read_text()
        for name, ki in (("lance_fish", 1181), ("paladin_lobster", 1182), ("scutum_crab", 1183)):
            self.assertRegex(enum, rf"\n  {name}:\s+{ki}\n")


if __name__ == "__main__":
    unittest.main()

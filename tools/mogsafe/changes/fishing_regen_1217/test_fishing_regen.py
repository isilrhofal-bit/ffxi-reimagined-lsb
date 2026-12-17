#!/usr/bin/env python3
"""
Offline checks of the fishing changes of 2026-12-17 (regen, keen angler's sense on items, Tiger
Shark and four fishing monsters) against retail minigames in snapshots/. No database:
sql/fishing_*.sql are parsed.

The angler's skill is not a Mogsafe column. skills.json holds it, read from each capture's 0x062
(fishing skill_base[48] at offset 0xE0, skill = (raw & 0x7FFF) >> 5) by skills.mjs; a cast takes
the last 0x062 before it.

What each check proves:
- The regen checks run a Python copy of fishing_formulas.h's Regen, with the constants read from
  the header, over every retail minigame whose angler skill and catch skill are known. They prove
  the formula fits retail as well as stated, not that the compiled server sends the same; the
  compiled formula is tested in src/test/tests/fishing_formulas_tests.cpp.
- The row checks prove sql/fishing_fish.sql and sql/fishing_mob.sql reproduce every retail
  minigame of the rows this change adds, under the formulas fishing_data_1217 checked.
- The source checks read the C++ text.

    python3 -I tools/mogsafe/changes/fishing_regen_1217/test_fishing_regen.py
"""

import bisect
import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

HERE = Path(__file__).resolve().parent
CASTS = Change(HERE).load("casts").records()
KEEN = Change(HERE).load("keen_messages").records()
SKILLS = json.loads((HERE / "skills.json").read_text())
FORMULAS = (REPO / "src/map/utils/fishing_formulas.h").read_text()
FISHINGUTILS = (REPO / "src/map/utils/fishingutils.cpp").read_text()


def table(name):
    return list(SqlFile.from_file(REPO / "sql" / f"{name}.sql").rows(name))


FISH = {r["fishid"]: r for r in table("fishing_fish")}
MOBS = {r["mobid"]: r for r in table("fishing_mob")}
RODS = {r["rodid"]: r for r in table("fishing_rod")}
LU_SHANG = {17386, 19320}
EBISU = {17011, 19321}
GOLDFISH_BASKET = 17013


def constant(name):
    match = re.search(rf"constexpr int {name}\s*= (\d+);", FORMULAS)
    if match is None:
        raise AssertionError(f"fishing_formulas.h has no {name}")
    return int(match.group(1))


def skill_at(cast):
    seq = SKILLS.get(cast["capture_id"])
    if not seq:
        return None
    k = bisect.bisect_right([i for i, _ in seq], cast["idx"]) - 1
    return seq[k][1] if k >= 0 else None


def minigames():
    """Every retail minigame with a known rod, angler skill, catch skill and stamina multiplier."""
    out = []
    for c in CASTS:
        if c["rod_id"] is None or c["rod_id"] == GOLDFISH_BASKET:
            continue
        skill = skill_at(c)
        if skill is None:
            continue
        if c["hook"] == "monster":
            row = MOBS.get(c["monster_id"])
            if row is None:
                continue
            catch_skill, legendary, kind = row["level"], False, "monster"
        else:
            row = FISH.get(c["item_id"] or c["sensed_id"])
            if row is None:
                continue
            catch_skill, legendary = row["skill_level"], bool(row["legendary"])
            kind = "item" if c["hook"] == "item" else "fish"
        half = (catch_skill + 36) // 2 * (9 + c["n_caught"]) // 10
        if half <= 0 or c["stamina"] % half or not 95 <= c["stamina"] // half <= 105:
            continue
        out.append(dict(cast=c, skill=skill, catch=catch_skill, legendary=legendary, kind=kind,
                        large=c["hook"] in ("large fish", "monster"), m=c["stamina"] // half))
    return out


def regen_new(g):
    rod = g["cast"]["rod_id"]
    regen = 128
    if g["large"] and rod not in EBISU:
        regen += 1
    if rod in LU_SHANG | EBISU:
        if g["legendary"]:
            regen -= 1 if rod in LU_SHANG else 2
        if g["kind"] == "monster":
            regen -= 3
    skill = g["skill"] + (constant("EbisuRegenSkillBonus") if rod in EBISU else 0)
    gap = min(skill - g["catch"], skill * constant("RegenDrainGapPercent") // 100)
    if gap > constant("RegenDrainThreshold"):
        regen -= (gap - constant("RegenDrainThreshold")) * skill * g["m"] // (constant("RegenDrainDivisor") * 100)
    else:
        excess = g["catch"] - skill - constant("RegenGainThreshold")
        if excess > 0:
            regen += excess * constant("RegenGainPercent") // 100
    return max(0, min(182, regen))


def regen_old(g):
    """CalculateRegen before this change."""
    rod = g["cast"]["rod_id"]
    regen = 128
    mod = 11 if rod == 17011 else 0
    if g["large"] and rod != 17011:
        regen += 1
    if rod in LU_SHANG | EBISU:
        if g["legendary"]:
            regen -= 1 if rod in LU_SHANG else 2
        if g["kind"] == "monster":
            regen -= 3
    s, cs = g["skill"], g["catch"]
    if cs <= s + mod - 12:
        div = 1.4 if rod in LU_SHANG else (1.3 if rod in EBISU else 1.5)
        regen -= min(1 + int(((s + mod) - 12 - cs) / div), regen)
    if g["kind"] == "fish" and cs - mod >= s + 24:
        mult = 0.45 if rod in LU_SHANG else (0.4 if rod in EBISU else 0.5)
        regen += 1 + int((cs - mod - (s + 24)) * mult)
    return max(0, min(182, regen))


GAMES = minigames()


def share(f, tolerance, games=GAMES):
    return sum(abs(f(g) - g["cast"]["regen"]) <= tolerance for g in games) / len(games)


class Regen(unittest.TestCase):
    def test_the_minigames_compared(self):
        self.assertEqual(len(CASTS), 37721)
        self.assertGreater(len(GAMES), 7000)

    def test_the_formula_fits_retail_as_the_header_states(self):
        # fishing_formulas.h: 85 percent exactly and 93 percent within 2
        self.assertGreaterEqual(share(regen_new, 0), 0.84)
        self.assertGreaterEqual(share(regen_new, 2), 0.93)

    def test_the_formula_fits_better_than_the_one_it_replaces(self):
        self.assertLess(share(regen_old, 0), 0.80)
        self.assertLess(share(regen_old, 2), 0.86)
        drains = [g for g in GAMES if g["skill"] - g["catch"] > 16]
        self.assertGreater(len(drains), 1000)
        self.assertGreater(share(regen_new, 2, drains), share(regen_old, 2, drains) + 0.4)

    def test_the_server_uses_the_formula_with_the_staminas_multiplier(self):
        self.assertIn("return formula::Regen(regenRod, regenCatch,", FISHINGUTILS)
        self.assertNotIn("drainDiff", FISHINGUTILS)
        self.assertEqual(FISHINGUTILS.count("= formula::RollStaminaMultiplier();"), 5)
        self.assertEqual(len(re.findall(r"= CalculateRegen\([^;]*staminaMultiplier", FISHINGUTILS)), 5)


class KeenItems(unittest.TestCase):
    def test_every_keen_item_sense_names_a_flagged_item(self):
        self.assertEqual(sum(r["n"] for r in KEEN), 94)
        named = {r["named"] for r in KEEN}
        flagged = {f for f, row in FISH.items() if row["item"] and row["flags"] & 0x02}
        self.assertEqual(named, {4443})
        self.assertEqual(flagged, named)

    def test_no_other_item_hook_was_keen(self):
        keen = [c for c in CASTS if c["hook"] == "item" and c["angler_sense"] in (2, 3)]
        self.assertEqual(len(keen), 98)
        for c in keen:
            if c["item_id"] is not None:
                with self.subTest(cast=c["lens_url"]):
                    self.assertEqual(c["item_id"], 4443)

    def test_the_item_branch_rolls_the_sense_for_flagged_items(self):
        self.assertIn("FISHFLAG_KEEN_ITEM = 0x02", (REPO / "src/map/utils/fishingutils.h").read_text())
        self.assertIn("(ItemSelection->fishFlags & FISHFLAG_KEEN_ITEM)", FISHINGUTILS)


def fits(cast, skill, difficulty, base_delay, base_move, large, legendary=False):
    rod = RODS[cast["rod_id"]]
    half = (skill + 36) // 2 * (9 + cast["n_caught"]) // 10
    attack = rod["fish_attack"] + (rod["lgd_bonus_attack"] if legendary else 0)
    delay_bonus = rod["lg_delay_bonus"] if large else rod["sm_delay_bonus"]
    move_bonus = rod["lg_move_bonus"] if large else rod["sm_move_bonus"]
    return (
        cast["stamina"] % half == 0 and 95 <= cast["stamina"] // half <= 105,
        difficulty * attack // 100 * 20 == cast["arrow_damage"],
        min(base_delay + delay_bonus, 15) == cast["arrow_delay"],
        min(base_move + move_bonus, 15) == cast["move_frequency"],
    )


class NewRows(unittest.TestCase):
    def test_tiger_shark_fits_every_retail_minigame(self):
        row = FISH[5817]
        casts = [c for c in CASTS if 5817 in (c["item_id"], c["sensed_id"])]
        self.assertEqual(len(casts), 12)
        for c in casts:
            with self.subTest(cast=c["lens_url"]):
                self.assertEqual(fits(c, row["skill_level"], row["difficulty"], row["base_delay"], row["base_move"], True), (True,) * 4)
        self.assertEqual(row["size_type"], 1)
        self.assertEqual(row["disabled"], 0)
        groups = table("fishing_group")
        self.assertIn(5817, {g["fishid"] for g in groups if g["groupid"] == 136})
        affinity = {(a["baitid"], a["fishid"]) for a in table("fishing_bait_affinity")}
        for bait in {c["bait_id"] for c in casts}:
            self.assertIn((bait, 5817), affinity)

    def test_the_four_monsters_fit_every_retail_minigame(self):
        new = {17293314, 17498115, 17498116, 17711106}
        casts = [c for c in CASTS if c["monster_id"] in new]
        self.assertEqual(len(casts), 6)
        for c in casts:
            mob = MOBS[c["monster_id"]]
            with self.subTest(cast=c["lens_url"]):
                self.assertEqual(mob["zoneid"], (c["monster_id"] >> 12) & 0x1FF)
                self.assertEqual(fits(c, mob["level"], mob["difficulty"], mob["base_delay"], mob["base_move"], True), (True,) * 4)


if __name__ == "__main__":
    unittest.main()

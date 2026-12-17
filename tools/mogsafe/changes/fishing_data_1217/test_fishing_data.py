#!/usr/bin/env python3
"""
Offline checks of the fishing data change of 2026-12-17 against every retail minigame in
snapshots/. No database: sql/fishing_*.sql are parsed.

What each check proves:
- The heal, difficulty, delay, move and stamina checks run Python copies of fishing_formulas.h
  (fishing_data.py) over every retail cast with sql/fishing_fish.sql and sql/fishing_rod.sql. They
  prove the rows fit retail under those formulas, not that the compiled server sends the same.
  The compiled formulas are tested in src/test/tests/fishing_formulas_tests.cpp.
- The source checks read the C++ text: that FishingCheck and CalculateHeal use the formulas,
  and that fishing_tests.cpp no longer needs a CMobEntity.

    python3 -I tools/mogsafe/changes/fishing_data_1217/test_fishing_data.py

FISHING_DATA_BASE=1 runs the same checks on the SQL of the commit this change starts from.
"""

import os
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import fishing_data as fd  # noqa: E402

REPO = fd.REPO
if os.environ.get("FISHING_DATA_BASE"):
    DATA = fd.Data(fish_sql=fd.base_sql("fishing_fish"), rod_sql=fd.base_sql("fishing_rod"))
else:
    DATA = fd.Data()
SRC = REPO / "src"
FISHINGUTILS = (SRC / "map/utils/fishingutils.cpp").read_text()


def recovery(rod, legendary):
    if legendary:
        return rod["lgd_recovery"] if "lgd_recovery" in rod.columns else rod["fish_recovery"]
    return rod["fish_recovery"]


class Base(unittest.TestCase):
    maxDiff = 200

    def assertIn(self, member, container, msg=None):  # noqa: N802, a short message for source text
        if isinstance(container, str) and member not in container:
            self.fail(msg or f"not found: {member}")
        super().assertIn(member, container, msg)

    def assertNotIn(self, member, container, msg=None):  # noqa: N802
        if isinstance(container, str) and member in container:
            self.fail(msg or f"found: {member}")
        super().assertNotIn(member, container, msg)


class Heal(Base):
    """Task 1: arrow_regen."""

    def test_every_cast_with_a_known_catch_fits(self):
        checked = 0
        for key, rows in DATA.by_catch().items():
            if key[0] == "fish" and key[1] not in DATA.fish:
                continue
            legendary = key[0] == "fish" and bool(DATA.fish[key[1]]["legendary"])
            for row in rows:
                rod = DATA.rods[row["rod_id"]]
                with self.subTest(catch=key, cast=row["lens_url"]):
                    self.assertEqual(fd.arrow_heal(row["arrow_damage"], recovery(rod, legendary), fd.keen(row)), row["arrow_regen"])
                checked += row["casts"]
        self.assertGreater(checked, 19000)

    def test_every_cast_of_an_unknown_catch_fits_one_of_the_rods_recoveries(self):
        for row in DATA.rows_with_rod():
            if DATA.catch_of(row) is not None:
                continue
            rod = DATA.rods[row["rod_id"]]
            # A monster is never legendary; a fish not named may be
            options = {recovery(rod, False)} if row["hook"] == "monster" else {recovery(rod, False), recovery(rod, True)}
            with self.subTest(cast=row["lens_url"]):
                self.assertIn(row["arrow_regen"], {fd.arrow_heal(row["arrow_damage"], r, fd.keen(row)) for r in options})

    def test_the_bug_rows_point_seven_is_the_keen_sense_lsb_already_applied(self):
        # Every cast whose heal is 7 steps is a keen-sense cast, and none of those has 10 steps
        for row in DATA.rows_with_rod():
            if row["arrow_regen"] % 10:
                self.assertTrue(fd.keen(row), row["lens_url"])

    def test_the_server_computes_it_so(self):
        self.assertIn("return formula::ArrowHeal(CalculateAttack(legendary, difficulty, rod), recovery, keenSense);", FISHINGUTILS)
        self.assertIn("return rod->lgdRecovery;", FISHINGUTILS)
        self.assertIn('rod->lgdRecovery  = rset->get<uint8>("lgd_recovery");', FISHINGUTILS)
        self.assertIn("CalculateHeal(Legendary{ FishSelection->legendary }, FishSelection->difficulty, rod, KeenSense::Yes)", FISHINGUTILS)
        self.assertNotIn("response->heal * 0.7f", FISHINGUTILS)


class Rows(Base):
    """Tasks 2 and 3: legendary, difficulty, size, delay, move and skill of every fishing_fish row."""

    def catches(self):
        return [(key, rows) for key, rows in DATA.by_catch().items() if key[0] == "fish" and key[1] in DATA.fish]

    def test_legendary_as_the_heal_on_lu_shangs_and_ebisu_shows(self):
        for key, rows in self.catches():
            settled = fd.settle(DATA, key, rows)
            if "legendary" in settled:
                with self.subTest(fish=DATA.fish[key[1]]["name"]):
                    self.assertEqual(DATA.fish[key[1]]["legendary"], settled["legendary"])

    def test_difficulty_fits_every_arrow_damage(self):
        for key, rows in self.catches():
            fish = DATA.fish[key[1]]
            with self.subTest(fish=fish["name"]):
                self.assertIn(fish["difficulty"], DATA.difficulties(rows, bool(fish["legendary"])))

    def test_size_is_the_one_retail_senses(self):
        for key, rows in self.catches():
            fish = DATA.fish[key[1]]
            with self.subTest(fish=fish["name"]):
                self.assertEqual({fd.large(r) for r in rows}, {fish["size_type"] == 1})

    def test_delay_and_move_fit_every_cast(self):
        for key, rows in self.catches():
            fish = DATA.fish[key[1]]
            with self.subTest(fish=fish["name"], first=min(r["lens_url"] for r in rows)):
                self.assertIn((fish["base_delay"], fish["base_move"]), DATA.delay_move_pairs(rows, fish["max_hook"]))

    def test_skill_fits_every_stamina(self):
        for fish_id in sorted({r["fish_id"] for r in DATA.staminas}):
            if fish_id not in DATA.fish or fish_id == fd.TINY_GOLDFISH:
                continue
            fish = DATA.fish[fish_id]
            with self.subTest(fish=fish["name"]):
                self.assertIn(fish["skill_level"], DATA.skills(fish_id, fish["max_hook"])[0])

    def test_lsbs_count_formulas_fit_no_multi_fish_catch(self):
        # LSB scaled the skill and the base before; retail scales the result (1,063 catches)
        multi = [r for r in DATA.staminas if r["n_caught"] > 1 and not r["sensed_only"]]
        self.assertGreater(sum(r["casts"] for r in multi), 1000)
        for row in multi:
            skill = DATA.fish[row["fish_id"]]["skill_level"]
            old = {m * ((int((1 + 0.1 * (row["n_caught"] - 1)) * skill) + 36) // 2) for m in range(95, 106)}
            with self.subTest(cast=row["lens_url"]):
                self.assertNotIn(row["stamina"], old)
                self.assertIn(row["stamina"], fd.staminas(skill, row["n_caught"]))

    def test_the_server_scales_the_result(self):
        self.assertIn("return formula::Stamina(staminaMultiplier, skill, count);", FISHINGUTILS)
        # fishing_regen_1217: each catch draws one multiplier for its stamina and its regen
        self.assertEqual(FISHINGUTILS.count("= formula::RollStaminaMultiplier();"), FISHINGUTILS.count("CalculateStamina(staminaMultiplier,"))
        self.assertEqual(FISHINGUTILS.count("return formula::DelayOrMove("), 2)


class Monsters(Base):
    """fishing_mob is left as it is: the same monster entity shows different values in retail."""

    def test_one_entity_shows_two_delays(self):
        # Ghost_Crab 16789505: 4 casts with delay 14 + Lu Shang's or Ebisu large bonus 1, and
        # 16789506 in the same zone 11; difficulty 16 and 15
        rows = DATA.by_catch()[("mob", 16789505)]
        pairs = DATA.delay_move_pairs([dict(r, angler_sense=1) for r in rows], 1)
        self.assertEqual({p[0] for p in pairs}, {14})


class Tests(Base):
    """Task 4: fishing_tests.cpp constructed a CMobEntity."""

    def test_no_fishing_test_needs_an_entity(self):
        for name in ("fishing_tests.cpp", "fishing_formulas_tests.cpp", "fishing_respawn_tests.cpp"):
            text = (SRC / "test/tests" / name).read_text()
            with self.subTest(file=name):
                self.assertIsNone(re.search(r"\bCMobEntity\s*(\{|\(|\w+\s*[{(;=])", text))
                self.assertNotIn("mob_entity.h", text)

    def test_the_cooldown_has_no_entity_dependency(self):
        header = (SRC / "map/utils/fishing_respawn.h").read_text()
        includes = [line for line in header.splitlines() if line.startswith("#include")]
        self.assertEqual(includes, ['#include "common/timer.h"'])
        mob = (SRC / "map/entities/mob_entity.cpp").read_text()
        self.assertEqual(mob.count("m_FishingRespawn.start(timer::now());"), 2)


if __name__ == "__main__":
    unittest.main()

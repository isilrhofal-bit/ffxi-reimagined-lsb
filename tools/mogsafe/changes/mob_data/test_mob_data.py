#!/usr/bin/env python3
"""
Offline tests of the shared parts of the mob data changes: the mob script index, the
fork block writer and id allocation, the spell list writer's edit rule, and LSB's MP
cost rule as the spells kind reads it.

    python3 -I tools/mogsafe/changes/mob_data/test_mob_data.py
"""

import importlib.util
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402


def load_gen(kind):
    spec = importlib.util.spec_from_file_location(f"gen_{kind}", HERE / kind / "gen.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LISTS = """\
CREATE TABLE `mob_spell_lists` (
  `spell_list_name` varchar(30) DEFAULT NULL,
  `spell_list_id` smallint(5) unsigned NOT NULL,
  `spell_id` smallint(3) unsigned NOT NULL,
  `min_level` tinyint(3) unsigned NOT NULL,
  `max_level` tinyint(3) unsigned NOT NULL
);

-- Seven (7)
INSERT INTO `mob_spell_lists` VALUES ('Seven',7,1,1,255);  -- Cure (1 ~ 255)
INSERT INTO `mob_spell_lists` VALUES ('Seven',7,2,1,255);  -- Cure II (1 ~ 255)
INSERT INTO `mob_spell_lists` VALUES ('Seven',7,3,1,255);  -- Cure III, added upstream after BASE
INSERT INTO `mob_spell_lists` VALUES ('Taken',4000,5,1,255);  -- a list someone else put in the block
-- Next Available: 4001

UNLOCK TABLES;
"""


class MobScripts(unittest.TestCase):
    def test_camel_case_script_is_found(self):
        path = common.mob_script("west_ronfaure", "Amanita")
        self.assertIsNotNone(path)
        self.assertEqual(path.parts[-3:], ("West_Ronfaure", "mobs", "Amanita.lua"))

    def test_hyphenated_zone_and_case(self):
        path = common.mob_script("abyssea_altepa", "bennu")
        self.assertIsNotNone(path)
        self.assertEqual(path.parent.parent.name, "Abyssea-Altepa")

    def test_dual_wield_script_text_is_read(self):
        # Maat_nin sets the dual wield mob mod; delay must see it through this lookup
        text = common.mob_scripts_text("chamber_of_oracles", ["Maat_nin", "No_Such_Mob"])
        self.assertIn("DUAL_WIELD", text)

    def test_delay_and_job_read_scripts_through_it(self):
        for kind in ("delay", "job"):
            gen = load_gen(kind)
            doc = common.mobs_yaml("chamber_of_oracles")
            self.assertIn("DUAL_WIELD", gen.script_text("chamber_of_oracles", doc, "Maat_nin", []), kind)


class ForkBlock(unittest.TestCase):
    HEADER = "-- fork header"
    END = "-- fork end"

    def test_region_is_replaced_and_nothing_else_changes(self):
        sql = SqlFile.from_text(LISTS)
        before = sql.text()
        common.write_block(sql, "mob_spell_lists", self.HEADER, self.END, [
            ("A (4001)", [(["A", 4001, 1, 1, 255], "Cure")]),
            ("B (4002)", [(["B", 4002, 2, 1, 255], "Cure II")]),
        ])
        once = sql.text()
        self.assertIn("('A',4001,1,1,255);  -- Cure", once)
        self.assertEqual([r["spell_list_id"] for r in common.block_rows(sql, "mob_spell_lists", self.HEADER, self.END)], [4001, 4002])
        # a second write with one list removes the other and leaves the rest as it was
        common.write_block(sql, "mob_spell_lists", self.HEADER, self.END, [
            ("A (4001)", [(["A", 4001, 1, 1, 255], "Cure")]),
        ])
        self.assertNotIn("4002", sql.text())
        common.write_block(sql, "mob_spell_lists", self.HEADER, self.END, [])
        self.assertEqual(sql.text(), before)

    def test_ids_skip_the_ones_in_use(self):
        self.assertEqual(common.allocate_ids(3, 4000, 4999, {4000, 4002}), [4001, 4003, 4004])
        with self.assertRaises(ValueError):
            common.allocate_ids(2, 4000, 4000, set())


class SpellListWriter(unittest.TestCase):
    def setUp(self):
        self.gen = load_gen("spells")
        self.names = {7: "Seven", 4001: "Retail_Mob"}
        self.spells = {s: (f"spell{s}", True) for s in range(1, 20)}

    def test_foreign_block_id_is_not_reused(self):
        sql = SqlFile.from_text(LISTS)
        self.assertEqual(self.gen.foreign_block_ids(sql), {4000})

    def test_existing_list_gets_only_the_planned_edits(self):
        sql = SqlFile.from_text(LISTS)
        base = {7: {1: (1, 255), 2: (1, 255)}}
        # the plan, made from BASE, adds 9 and removes 2; row 3 came later and stays
        final = {7: {1: (1, 255), 9: (5, 255)}}
        self.gen.write_lists(final, self.names, self.spells, base, sql)
        held = sorted(r["spell_id"] for r in sql.rows("mob_spell_lists") if r["spell_list_id"] == 7)
        self.assertEqual(held, [1, 3, 9])
        # the foreign row in the block is untouched
        self.assertEqual([r["spell_id"] for r in sql.rows("mob_spell_lists") if r["spell_list_id"] == 4000], [5])

    def test_new_list_goes_in_the_region_and_a_rerun_is_the_same(self):
        sql = SqlFile.from_text(LISTS)
        final = {4001: {4: (10, 255)}}
        self.gen.write_lists(final, self.names, self.spells, {}, sql)
        once = sql.text()
        self.gen.write_lists(final, self.names, self.spells, {}, sql)
        self.assertEqual(sql.text(), once)
        self.assertIn(self.gen.BLOCK_HEADER, once)
        self.assertIn("('Retail_Mob',4001,4,10,255)", once)


class SpellCost(unittest.TestCase):
    def test_lsb_mp_rule(self):
        gen = load_gen("spells")
        rows = {r["name"]: r for r in SqlFile.from_file(common.ROOT / "sql" / "spell_list.sql").rows("spell_list")}
        self.assertTrue(gen.costs_mp(rows["indi-regen"]))   # geomancy costs MP
        self.assertTrue(gen.costs_mp(rows["cure"]))
        self.assertFalse(gen.costs_mp(rows["utsusemi_ichi"]))  # ninjutsu does not
        self.assertFalse(gen.costs_mp(rows["armys_paeon"]))    # songs do not
        self.assertNotIn("geo", gen.MP_JOBS)  # mobutils.cpp gives GEO and RUN no MP

    def test_species_mp_base_is_inherited(self):
        self.assertIn("mp_base", common.species_mob_mods("rafflesia"))


if __name__ == "__main__":
    unittest.main()

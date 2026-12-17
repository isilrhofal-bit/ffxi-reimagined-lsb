#!/usr/bin/env python3
"""
Action result fields (0x028) against retail. Run: python3 -I <this file>

Offline, without the map server or the database. The snapshots in snapshots/ are retail
(queries.toml says what each holds). The tests check that retail does what the server is now
written to do, and that the server's sources and data do it:

- the defeated bit (result.info bit 1): retail sets it on the result whose own damage defeated
  the target, for spells and job abilities as for melee and weapon skills, and not when an added
  effect, a skillchain or a reaction dealt the damage. Every C++ path that gets a spell's or job
  ability's result from a script records the defeat after the script (action_t::recordDefeat);
  src/test/tests/action_result_defeat_tests.cpp tests recordDefeat itself.
- hit distortion and knockback of spell results: only blue magic has them in retail, on the AoE
  variant (message 264) too, and sql/blue_spell_list.sql has retail's knockback.
- a Corsair bust (message 426): result.info is the die's face; test_double_up.lua runs
  useDoubleUp.
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]


def snapshot(name):
    data = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def blue_spell_knockback():
    """spellid -> knockback (None for NULL) from sql/blue_spell_list.sql; commented rows skipped."""
    rows = {}
    for line in (ROOT / "sql" / "blue_spell_list.sql").read_text().splitlines():
        match = re.match(r"INSERT INTO `blue_spell_list` VALUES \((\d+),(?:\s*[\d]+,){7}\s*(NULL|\d+)\);", line)
        if match:
            rows[int(match.group(1))] = None if match.group(2) == "NULL" else int(match.group(2))
    return rows


class DefeatedBit(unittest.TestCase):
    def test_retail_sets_it_on_the_result_whose_damage_defeated(self):
        """
        For every category where info is a flag field, the result that dealt the defeating
        damage itself (main) carries the bit in at least 90 % of defeats; spells (4) and job
        abilities (6, message 110) among them.
        """
        totals = {}
        for row in snapshot("killing_results"):
            if row["dealt_by"] != "main":
                continue
            key = (row["category"], row["message"])
            with_bit, total = totals.get(key, (0, 0))
            totals[key] = (with_bit + row["n"] * row["defeated_bit"], total + row["n"])

        for key in [(1, 1), (2, 352), (3, 185), (4, 2), (4, 252), (4, 264), (6, 110), (11, 185), (13, 317)]:
            with_bit, total = totals[key]
            self.assertGreaterEqual(with_bit / total, 0.9, f"category {key[0]} message {key[1]}: {with_bit} of {total}")

    def test_retail_does_not_set_it_for_added_effect_skillchain_or_reaction_damage(self):
        rows = [row for row in snapshot("killing_results") if row["dealt_by"] in ("proc", "react")]
        self.assertGreater(sum(row["n"] for row in rows), 7000)
        for row in rows:
            self.assertEqual(row["defeated_bit"], 0, row)

    def test_retail_keeps_rune_fencer_info_when_the_target_dies(self):
        """Lunge and Swipe (15) send the rune element in info: even values, no bit 1 added."""
        rows = [row for row in snapshot("dancer_rune_fencer_info") if row["category"] == 15]
        self.assertTrue(rows)
        for row in rows:
            self.assertGreater(row["defeated_after"], 0)
            self.assertEqual(row["info"] & 1, 0, row)

    def test_every_script_result_records_its_defeat(self):
        """
        Every call of luautils::OnSpellCast or luautils::OnUseAbility in the entities reads
        whether its target was alive just before and records the defeat just after.
        """
        calls = 0
        for path in sorted((ROOT / "src" / "map" / "entities").glob("*.cpp")):
            lines = path.read_text().splitlines()
            for number, line in enumerate(lines):
                match = re.search(r"luautils::(OnSpellCast|OnUseAbility)\(this, (\w+),", line)
                if not match:
                    continue
                calls += 1
                target = match.group(2)
                where = f"{path.name}:{number + 1}"
                self.assertRegex(lines[number - 1], rf"const bool\s+targetWasAlive\s*=\s*{target}->isAlive\(\);", where)
                self.assertRegex(lines[number + 1], rf"action\.recordDefeat\(actionResult, targetWasAlive, {target}->isDead\(\)\);", where)
        # One spell path, five ability paths (character AoE and single, mob AoE and single, pet).
        self.assertEqual(calls, 6)


class SpellScale(unittest.TestCase):
    def test_only_blue_magic_has_distortion_or_knockback(self):
        """
        Every spell is blue magic: an id from 512 to 767, the client's blue magic range, and
        group 3 (SPELLGROUP_BLUE) where sql/spell_list.sql has it (some, such as Sweeping Gouge
        717, are not in LSB yet).
        """
        groups = {}
        for line in (ROOT / "sql" / "spell_list.sql").read_text().splitlines():
            match = re.match(r"(?:-- )?INSERT INTO `spell_list` VALUES \((\d+),'[^']*',0x[0-9A-Fa-f]+,(\d+),", line)
            if match:
                groups[int(match.group(1))] = int(match.group(2))
        rows = snapshot("spell_scale")
        self.assertGreater(len(rows), 50)
        for row in rows:
            self.assertTrue(512 <= row["spell_id"] < 768, row)
            self.assertEqual(groups.get(row["spell_id"], 3), 3, row)

    def test_aoe_targets_of_blue_physical_spells_have_distortion(self):
        """Retail sends the distortion on message 264 too; the server's check accepts it."""
        aoe = [row for row in snapshot("spell_scale") if row["message"] == 264]
        self.assertGreater(sum(row["with_distortion"] for row in aoe), 150)
        source = (ROOT / "src" / "map" / "entities" / "battle_entity.cpp").read_text()
        condition = re.search(r"if \(PSpell->getSpellGroup\(\) == SPELLGROUP_BLUE && PSpell->getElement\(\) == ELEMENT_NONE &&(.*?)\)\n", source, re.S)
        self.assertIsNotNone(condition)
        self.assertIn("xi::MsgBasic::TargetTakesDamage", condition.group(1))

    def test_blue_spell_knockback_is_retail(self):
        """
        Every spell LSB has with a knockback in retail has the largest value seen; others have
        none. Sudden Lunge shows 4 in 357 of 360 results and 2 in 3 (a target's knockback
        reduction).
        """
        blue = blue_spell_knockback()
        retail = {}
        for row in snapshot("spell_scale"):
            if row["spell_id"] not in blue:
                continue  # commented out in sql/blue_spell_list.sql: not in LSB yet
            values = retail.setdefault(row["spell_id"], set())
            values.update(row["knockback_values"])
        for spell, values in sorted(retail.items()):
            want = max(values) or None
            self.assertEqual(blue[spell], want, f"spell {spell}: retail knockback {sorted(values)}")


class CorsairBust(unittest.TestCase):
    def test_retail_sends_the_die_face(self):
        """After a total of 7 to 10, a bust shows more than one value, none above 6."""
        seen = {}
        for row in snapshot("bust_info"):
            self.assertLessEqual(row["info"], 6, row)
            if row["n"] >= 2:
                self.assertGreaterEqual(row["previous_total"] + row["info"], 12, row)
                seen.setdefault(row["previous_total"], set()).add(row["info"])
        for total in (7, 8, 9, 10):
            self.assertGreater(len(seen[total]), 1, total)
            self.assertIn(6, seen[total], total)

    def test_double_up_sends_the_die_face(self):
        luajit = shutil.which("luajit")
        if not luajit:
            self.skipTest("luajit not installed")
        result = subprocess.run(
            [luajit, str(HERE / "test_double_up.lua")], cwd=ROOT, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    sys.exit(unittest.main())

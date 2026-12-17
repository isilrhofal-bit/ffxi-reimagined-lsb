#!/usr/bin/env python3
"""
Checks the blue magic spells 700 to 751 that this change enables in sql/spell_list.sql and
sql/blue_spell_list.sql, and their scripts, against retail:

- dat_spells.json, the retail client's own spell table (MP, cast and recast time, element,
  targets, level, range and area; help texts), read by dat_spells.py;
- snapshots/*.json, retail captures from Mogsafe (queries.toml says what each holds).

spell_effects.lua runs the real scripts under luajit, without the map server or the database.
No test opens a database connection.

    python3 -I tools/mogsafe/changes/blue_spells_1217/test_blue_spells.py
"""

import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

# The spells this change enables. 702 had a script already.
ENABLED = set(range(700, 724)) | set(range(725, 729)) | {744, 745, 746, 747, 748, 749, 751}

# Retail spells this change leaves out, and why.
LEFT_OUT = {
    724: "no retail capture of its animation or its effect",
    750: "LSB has no status effect script for Mighty Guard (604); its potencies have no evidence",
    752: "no retail capture of its animation or its effect",
    753: "no retail capture of its animation or its effect",
}

# spell_list.sql column order.
SPELL_COLUMNS = [
    "spellid", "name", "jobs", "group", "family", "element", "zonemisc", "validTargets", "skill",
    "mpCost", "castTime", "recastTime", "message", "magicBurstMessage", "animation", "animationTime",
    "AOE", "base", "multiplier", "CE", "VE", "requirements", "spell_range", "radius", "content_tag",
    "status_effect", "status_effect_tier",
]
BLUE_COLUMNS = [
    "spellid", "mob_skill_id", "set_points", "trait_category", "trait_category_weight", "primary_sc",
    "secondary_sc", "tertiary_sc", "knockback",
]

# DAT values to spell_list values. LSB's spell_list keeps its own codes; these are the ones its
# active blue magic rows use for the same DAT values.
DAT_ELEMENT = {0: "FIRE", 1: "ICE", 2: "WIND", 3: "EARTH", 4: "THUNDER", 5: "WATER", 6: "LIGHT", 7: "DARK", 15: "NONE"}
DAT_TARGETS = {1: 1, 32: 4}                                                # self, enemy
DAT_RANGE = {2: 30, 4: 50, 7: 80, 8: 100, 9: 120, 10: 140, 12: 200, 15: 0}  # byte 0x45
DAT_RADIUS = {0: 0, 4: 50, 8: 100, 15: 0}                                   # byte 0x46
DAT_AOE = {0: 0, 1: 1, 2: 2, 3: 1}                                          # byte 0x47; 3 is around the caster

# xi.skillchainType values (scripts/enum/skillchain.lua) as blue_spell_list stores them.
SKILLCHAIN = {
    "NONE": 0, "LIGHT": 1, "DARKNESS": 2, "GRAVITATION": 3, "FRAGMENTATION": 4, "DISTORTION": 5,
    "FUSION": 6, "COMPRESSION": 7, "LIQUEFACTION": 8, "INDURATION": 9, "REVERBERATION": 10,
    "TRANSFIXION": 11, "SCISSION": 12, "DETONATION": 13, "IMPACTION": 14,
}

# Retail result messages: damage, area damage, buff, area buff, recovers HP, drains HP,
# enfeeble, area enfeeble.
DAMAGE = {2, 264}
MAGIC_BURST = 252

# The help text's word for the number of hits.
HITS = {"twofold": 2, "threefold": 3, "fourfold": 4, "fivefold": 5}

# The help text's added effect, as the status effect a script gives.
HELP_EFFECT = {
    "Slow": "SLOW", "Paralysis": "PARALYSIS", "Drown": "DROWN", "Flash": "FLASH", "Weight": "WEIGHT",
    "Poison": "POISON", "Decreases defense": "DEFENSE_DOWN", "Decreases attack": "ATTACK_DOWN", "Burn": "BURN",
    "Terror": "TERROR", "Stun": "STUN", "Petrification": "PETRIFICATION", "Silence": "SILENCE", "Bind": "BIND",
}


def sql_rows(path, table, width):
    """{spell id: {column: text}} of the active rows; raises on a row that does not parse."""
    pattern = re.compile(rf"^INSERT INTO `{table}` VALUES \((.*)\);")
    rows = {}
    for line in (REPO / path).read_text().splitlines():
        match = pattern.match(line)
        if not match:
            continue
        values = re.findall(r"'[^']*'|[^,]+", match.group(1))
        if len(values) != width:
            raise AssertionError(f"{path}: {len(values)} values, not {width}: {line}")
        rows[int(values[0])] = [v.strip().strip("'") for v in values]
    return rows


def spell_list():
    return {k: dict(zip(SPELL_COLUMNS, v)) for k, v in sql_rows("sql/spell_list.sql", "spell_list", 27).items()}


def blue_spell_list():
    return {k: dict(zip(BLUE_COLUMNS, v)) for k, v in sql_rows("sql/blue_spell_list.sql", "blue_spell_list", 9).items()}


def dat():
    return {int(k): v for k, v in json.loads((HERE / "dat_spells.json").read_text())["spells"].items()}


def snapshot(name):
    data = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def status_ids():
    """{NAME: id} from data/status_effects.yaml, the source of xi.effect."""
    text = (REPO / "data/status_effects.yaml").read_text()
    return {name.upper(): int(i) for name, i in re.findall(r"^  ([a-z0-9_]+):\n    id: (\d+)", text, re.M)}


def run_scripts(names):
    """{script name: [(fact, values...)]} from spell_effects.lua."""
    luajit = shutil.which("luajit")
    if luajit is None:
        raise unittest.SkipTest("luajit is not installed")

    paths = [f"scripts/actions/spells/blue/{name}.lua" for name in names]
    output = subprocess.run(
        [luajit, str(HERE / "spell_effects.lua"), *paths],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    ).stdout

    facts = {}
    for line in output.splitlines():
        script, fact, *values = line.split(" ")
        facts.setdefault(script, []).append((fact, *values))
    return facts


def help_effects(text):
    found = set()
    for phrase in re.findall(r"Additional effect: ([A-Za-z ]+?)(?:\.| Additional|$)", text):
        if phrase in HELP_EFFECT:
            found.add(HELP_EFFECT[phrase])
    return found


class Tables(unittest.TestCase):
    def test_rows_parse_and_enabled_spells_are_active(self):
        spells, blue = spell_list(), blue_spell_list()
        for spell_id in sorted(ENABLED):
            with self.subTest(spell=spell_id):
                self.assertIn(spell_id, spells)
                self.assertIn(spell_id, blue)
                self.assertEqual(spells[spell_id]["group"], "3")     # SPELLGROUP_BLUE
                self.assertEqual(spells[spell_id]["skill"], "@SKILL_BLUE")
                self.assertNotIn("?", spells[spell_id].values())
        for spell_id in LEFT_OUT:
            self.assertNotIn(spell_id, spells, LEFT_OUT[spell_id])

    def test_values_are_the_retail_dat(self):
        spells, table = spell_list(), dat()
        for spell_id in sorted(ENABLED):
            row, d = spells[spell_id], table[spell_id]
            with self.subTest(spell=spell_id, name=d["name"]):
                self.assertEqual(int(row["mpCost"]), d["mp"])
                self.assertEqual(int(row["castTime"]), d["cast_ms"])
                self.assertEqual(int(row["recastTime"]), d["recast_ms"])
                self.assertEqual(row["element"], f"@ELEMENT_{DAT_ELEMENT[d['element']]}")
                self.assertEqual(int(row["validTargets"]), DAT_TARGETS[d["targets"]])
                self.assertEqual(int(row["spell_range"]), DAT_RANGE[d["byte_45"]])
                self.assertEqual(int(row["radius"]), DAT_RADIUS[d["byte_46"]])
                # BLU's level is byte 15 of the 22-byte job level field.
                self.assertEqual(int(row["jobs"][2:][30:32], 16), d["blu_level"])
                if d["targets"] != 1:
                    self.assertEqual(int(row["AOE"]), DAT_AOE[d["byte_47"]])

    def test_values_are_the_retail_results(self):
        spells, blue = spell_list(), blue_spell_list()
        by_spell = {}
        for row in snapshot("results"):
            by_spell.setdefault(row["spell_id"], []).append(row)

        for spell_id in sorted(ENABLED):
            rows = by_spell[spell_id]
            spell = spells[spell_id]
            # Message 84 and 106 rows are interruptions with the generic animation 508.
            cast = [r for r in rows if 508 not in r["animations"]]
            messages = {r["message"] for r in cast}
            with self.subTest(spell=spell_id):
                self.assertEqual({a for r in cast for a in r["animations"]}, {int(spell["animation"])}, rows[0]["lens_url"])
                self.assertIn(int(spell["message"]), messages, rows[0]["lens_url"])
                if MAGIC_BURST in messages:
                    self.assertEqual(int(spell["magicBurstMessage"]), MAGIC_BURST)
                # The server sends hit distortion for blue magic without an element (physical).
                # Retail does not show it on every hit: Saurian Slide's one result has none.
                if any(r["with_distortion"] for r in cast if r["message"] in DAMAGE):
                    self.assertEqual(spell["element"], "@ELEMENT_NONE")
                # No retail damage result has a knockback.
                knockback = max(k for r in cast if r["message"] in DAMAGE for k in r["knockback_values"]) if messages & DAMAGE else 0
                self.assertEqual(blue[spell_id]["knockback"], "NULL" if knockback == 0 else str(knockback))
                # A self buff spreads with Diffusion (AOE 6) where retail shows it reaching others (266).
                if 266 in messages:
                    self.assertEqual(int(spell["AOE"]), 6)

    def test_unbridled_learning_requirement(self):
        """
        A spell retail players cast without Unbridled Learning has no requirement; one only ever
        cast after it (Carcharian Verve 48 of 48, Cruel Joke 1 of 1) has SPELLREQ_UNBRIDLED_LEARNING.
        """
        spells = spell_list()
        checked = 0
        for row in snapshot("unbridled"):
            if row["spell_id"] not in ENABLED:
                continue
            want = 16 if row["after_unbridled"] == row["casts"] else 0
            with self.subTest(spell=row["spell_id"], casts=row["casts"], after=row["after_unbridled"]):
                self.assertEqual(int(spells[row["spell_id"]]["requirements"]), want, row["lens_url"])
            checked += 1
        self.assertGreater(checked, 20)

    def test_learned_from_the_retail_mob_skill(self):
        blue = blue_spell_list()
        rows = [r for r in snapshot("learned") if r["spell_id"] in ENABLED]
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(int(blue[row["spell_id"]]["mob_skill_id"]), row["skill_id"], row["lens_url"])

    def test_skillchains_retail_closed(self):
        """
        Thrashing Assault (709) closed Fusion (proc message 293) and Light (288): it has Fusion.
        Sinker Drill (714) closed Reverberation (297) after Evisceration (Gravitation,
        Transfixion) and Darkness (289) after Chant du Cygne (Light, Distortion): it has
        Reverberation (Transfixion then Reverberation) and Gravitation (Distortion then
        Gravitation makes Darkness). LSB's commented row had Induration and Distortion; with
        Distortion, Evisceration's Gravitation would have closed Darkness, not Reverberation.
        """
        closed = {}
        for row in snapshot("skillchains"):
            closed.setdefault(row["spell_id"], set()).add(row["closed"])
        self.assertEqual(closed[709], {288, 293})
        self.assertEqual(closed[714], {289, 297})

        blue = blue_spell_list()
        self.assertIn(SKILLCHAIN["FUSION"], (int(blue[709]["primary_sc"]), int(blue[709]["secondary_sc"])))
        self.assertEqual((int(blue[714]["primary_sc"]), int(blue[714]["secondary_sc"])),
                         (SKILLCHAIN["GRAVITATION"], SKILLCHAIN["REVERBERATION"]))


class Scripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spells = spell_list()
        cls.blue = blue_spell_list()
        cls.dat = dat()
        names = [cls.spells[s]["name"] for s in sorted(ENABLED) if s in cls.spells]
        missing = [n for n in names if not (REPO / f"scripts/actions/spells/blue/{n}.lua").exists()]
        cls.missing = missing
        cls.facts = run_scripts([n for n in names if n not in missing]) if names else {}

    def facts_of(self, spell_id):
        name = self.spells[spell_id]["name"]
        self.assertNotIn(name, self.missing, f"scripts/actions/spells/blue/{name}.lua does not exist")
        facts = {}
        for fact, *values in self.facts[name]:
            facts.setdefault(fact, []).append(values)
        return facts

    def test_every_enabled_spell_has_a_script_that_runs(self):
        for spell_id in sorted(ENABLED):
            with self.subTest(spell=spell_id):
                self.assertIn(spell_id, self.spells)
                self.assertIn("returned", self.facts_of(spell_id))

    def test_damage_kind_and_hits(self):
        """
        A spell without an element in the DAT (its retail damage shows hit distortion) is
        physical, with as many hits as its help text says and the skillchain properties of its
        blue_spell_list row; any other damage spell deals damage of its DAT element.
        """
        for spell_id in sorted(ENABLED):
            facts = self.facts_of(spell_id)
            d = self.dat[spell_id]
            kind = facts.get("kind", [["buff"]])[0][0]
            with self.subTest(spell=spell_id, name=d["name"]):
                if self.spells[spell_id]["element"] == "@ELEMENT_NONE":
                    self.assertEqual(kind, "physical")
                    words = [HITS[w] for w in HITS if w in d["help"]]
                    self.assertEqual(int(facts["numHits"][0][0]), words[0] if words else 1)
                    sc = [SKILLCHAIN[x] for x in facts["skillchain"][0]]
                    self.assertEqual(sc, [int(self.blue[spell_id]["primary_sc"]), int(self.blue[spell_id]["secondary_sc"])])
                elif kind in ("magical", "draining"):
                    element = DAT_ELEMENT[d["element"]]
                    self.assertEqual(facts["damageType"][0][0], element)

    def test_added_effects_are_the_help_texts(self):
        for spell_id in sorted(ENABLED):
            facts = self.facts_of(spell_id)
            d = self.dat[spell_id]
            given = {v[0] for v in facts.get("addedEffect", [])}
            with self.subTest(spell=spell_id, name=d["name"]):
                self.assertEqual(given, help_effects(d["help"]))
                self.assertEqual("dispel" in facts, "Dispel" in d["help"])

    def test_effects_last_as_long_as_in_retail(self):
        """
        Each status effect retail captures show from these spells (snapshots/effects.json) is
        the one the script gives, and lasts between the 10th and 90th percentile seen (1 s slack;
        a resist or gear only changes it from there).
        """
        ids = status_ids()
        checked = 0
        for row in snapshot("effects"):
            spell_id = row["spell_id"]
            if spell_id not in ENABLED or (row["named"] and not row["own_cast"] and spell_id == 710):
                continue  # Erratic Flutter cast by someone else carries their duration gear.
            if spell_id == 722 and row["status_id"] == 404:
                continue  # once, 3.8 s: not the spell's own effect (Petrification is 7)
            facts = self.facts_of(spell_id)
            given = {}
            for fact in ("addedEffect", "status", "enfeeble"):
                for name, duration in facts.get(fact, []):
                    given[ids[name]] = float(duration)
            low, _, high = (v / 1000 for v in row["duration_ms"])
            with self.subTest(spell=spell_id, status=row["status_id"]):
                self.assertIn(row["status_id"], given, row["lens_url"])
                self.assertGreaterEqual(given[row["status_id"]], low - 1, row["lens_url"])
                self.assertLessEqual(given[row["status_id"]], high + 1, row["lens_url"])
            checked += 1
        self.assertGreaterEqual(checked, 11)

    def test_buff_status_effect_column(self):
        """spell_list.status_effect of a buff is what its script returns, the effect retail names (230)."""
        ids = status_ids()
        named = {}
        for row in snapshot("results"):
            if row["message"] == 230 and row["spell_id"] in ENABLED:
                named[row["spell_id"]] = row["value_max"]
        self.assertEqual(set(named), {700, 710, 745})
        for spell_id, status in named.items():
            facts = self.facts_of(spell_id)
            with self.subTest(spell=spell_id):
                self.assertEqual(ids[facts["returned"][0][0]], status)
                self.assertEqual(self.spells[spell_id]["status_effect"], f"@EFFECT_{facts['returned'][0][0]}")


if __name__ == "__main__":
    unittest.main()

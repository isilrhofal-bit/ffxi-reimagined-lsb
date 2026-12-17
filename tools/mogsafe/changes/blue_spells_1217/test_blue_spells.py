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
    750: "LSB has no status effect script for Mighty Guard (604); captures settle only its defense "
         "(+25%, snapshots/mighty_guard_defense.json), not its magic defense or haste",
    752: "no retail capture of its animation or its effect",
    668: "Magic Barrier: LSB's Magic Shield power 1 nullifies all magic damage, a monster's potency; no "
         "capture shows a player's shield (absorb amount or reduction), and it has no capture at all",
    741: "Pyric Bulwark: LSB's Physical Shield power 1 nullifies all physical damage, a monster's potency; "
         "retail names the effect (150, https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30708) but no "
         "capture shows what a player's shield absorbs or reduces",
    753: "no retail capture of its animation or its effect",
}

# blu-left-1217: the active blue magic spells that had no script. Retail captures exist for all but
# 663, 683, 684, 694 and 696, whose scripts follow the DAT and LSB convention only. Two more had
# none, 668 and 741; they are disabled (LEFT_OUT).
SCRIPTED = {
    656, 657, 659, 663, 665, 667, 670, 672, 674, 681, 683, 684, 685, 686, 687, 689, 694, 695, 696, 699,
    736, 737, 738, 739, 740, 742, 743,
}
CHECKED = ENABLED | SCRIPTED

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

# xi::SkillchainType, which the server reads blue_spell_list.primary_sc and secondary_sc as
# (src/map/spell.cpp) and xi.skillchainType in Lua: data/enums/skillchain_type.yaml.
SKILLCHAIN = {
    name.upper(): int(value)
    for name, value in re.findall(r"^  ([a-z_]+):\s+(\d+)", (REPO / "data/enums/skillchain_type.yaml").read_text(), re.M)
}

# Retail result messages: damage, area damage, buff, area buff, recovers HP, drains HP,
# enfeeble, area enfeeble.
DAMAGE = {2, 264}
MAGIC_BURST = 252

# The help text's word for the number of hits.
HITS = {"twofold": 2, "threefold": 3, "fourfold": 4, "fivefold": 5}

# The help text's added effect, as the status effects a script gives.
HELP_EFFECT = {
    "Slow": {"SLOW"}, "Paralysis": {"PARALYSIS"}, "Drown": {"DROWN"}, "Flash": {"FLASH"}, "Weight": {"WEIGHT"},
    "Poison": {"POISON"}, "Decreases defense": {"DEFENSE_DOWN"}, "Decreases attack": {"ATTACK_DOWN"},
    "Burn": {"BURN"}, "Terror": {"TERROR"}, "Stun": {"STUN"}, "Petrification": {"PETRIFICATION"},
    "Silence": {"SILENCE"}, "Bind": {"BIND"}, "Lowers target's magic defense": {"MAGIC_DEF_DOWN"},
    "Accuracy Down": {"ACCURACY_DOWN"}, "Weakens defense": {"DEFENSE_DOWN"},
    "Lowers attack, defense, and accuracy": {"ATTACK_DOWN", "DEFENSE_DOWN", "ACCURACY_DOWN"},
}
# Effects a help text names outside an "Additional effect:" clause.
HELP_PHRASE = {
    "lowers enemies' defense and magic defense": {"DEFENSE_DOWN", "MAGIC_DEF_DOWN"},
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
    for phrase in re.findall(r"Additional effect: \"?([A-Za-z ,']+?)\.?\"?(?:\.| Additional|$)", text):
        found |= HELP_EFFECT.get(phrase, set())
    for phrase, effects in HELP_PHRASE.items():
        if phrase in text:
            found |= effects
    return found


def retail_results():
    """{spell id: [results.json and results_left.json rows]}."""
    by_spell = {}
    for row in snapshot("results") + snapshot("results_left"):
        by_spell.setdefault(row["spell_id"], []).append(row)
    return by_spell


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
        for spell_id in sorted(CHECKED):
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

    def test_every_active_blue_row_is_the_dat(self):
        """
        Every active blue magic row of sql/spell_list.sql, not only the ones this change enabled,
        has the DAT's MP, cast and recast time, blue mage level and element. Before blu-left-1217
        eight did not: Metallic Body (517), MP Drainkiss (521), Warm-Up (636), Amplification
        (642), Magic Hammer (646), Zephyr Mantle (647), Triumphant Roar (655) and Benthic
        Typhoon (670).
        """
        table = dat()
        active = {k: v for k, v in spell_list().items() if v["group"] == "3"}
        self.assertGreater(len(active), 180)
        for spell_id, row in sorted(active.items()):
            d = table[spell_id]
            with self.subTest(spell=spell_id, name=d["name"]):
                self.assertEqual(
                    (int(row["mpCost"]), int(row["castTime"]), int(row["recastTime"]), int(row["jobs"][2:][30:32], 16), row["element"]),
                    (d["mp"], d["cast_ms"], d["recast_ms"], d["blu_level"], f"@ELEMENT_{DAT_ELEMENT[d['element']]}"),
                )

    def test_every_active_blue_spell_has_a_script(self):
        """
        The server runs scripts/actions/spells/blue/<name>.lua for a spell; an active row without
        one casts without effect. Before blu-left-1217, 29 active rows had none: SCRIPTED, and
        668 and 741, now disabled (LEFT_OUT).
        """
        active = {k: v for k, v in spell_list().items() if v["group"] == "3"}
        missing = {k for k, v in active.items() if not (REPO / f"scripts/actions/spells/blue/{v['name']}.lua").exists()}
        self.assertEqual(missing, set())

    def test_values_are_the_retail_results(self):
        spells, blue = spell_list(), blue_spell_list()
        by_spell = retail_results()

        for spell_id in sorted(CHECKED):
            if spell_id not in by_spell:
                self.assertIn(spell_id, SCRIPTED)  # 663, 683, 684, 694, 696: no capture
                continue
            rows = by_spell[spell_id]
            spell = spells[spell_id]
            # Message 84 and 106 rows are interruptions with the generic animation 508.
            cast = [r for r in rows if 508 not in r["animations"]]
            messages = {r["message"] for r in cast}
            with self.subTest(spell=spell_id):
                self.assertEqual({a for r in cast for a in r["animations"]}, {int(spell["animation"])}, rows[0]["lens_url"])
                if spell_id == 686:
                    # Mortal Ray: 131 results, all "no effect" (75); none shows Doom landing, whose
                    # message is 237 as for every other blue magic enfeeble.
                    self.assertEqual(messages, {75}, rows[0]["lens_url"])
                    self.assertEqual(int(spell["message"]), 237)
                else:
                    self.assertIn(int(spell["message"]), messages, rows[0]["lens_url"])
                if MAGIC_BURST in messages:
                    self.assertEqual(int(spell["magicBurstMessage"]), MAGIC_BURST)
                # The server sends hit distortion for blue magic without an element (physical).
                # Retail does not show it on every hit: Saurian Slide's one result has none.
                if any(r["with_distortion"] for r in cast if r["message"] in DAMAGE):
                    self.assertEqual(spell["element"], "@ELEMENT_NONE")
                # Retail damage results have no knockback, but Tourbillion's (7).
                knockback = max(k for r in cast if r["message"] in DAMAGE for k in r["knockback_values"]) if messages & DAMAGE else 0
                self.assertEqual(blue[spell_id]["knockback"], "NULL" if knockback == 0 else str(knockback))
                # A self buff spreads with Diffusion (AOE 6) where retail shows it reaching others (266).
                if 266 in messages:
                    self.assertEqual(int(spell["AOE"]), 6)

    def test_mighty_guard_defense_is_the_only_settled_potency(self):
        """
        Mighty Guard (750) raised the recording character's defense by 25% (after / before =
        1.249 to 1.250, VIT unchanged) in 9 of 26 casts; the others overlap another defense
        change or no status update. Its magic defense and haste do not show in any packet, so
        750 stays out (LEFT_OUT).
        """
        ratios = [r["def_after"] / r["def_before"] for r in snapshot("mighty_guard_defense")
                  if r["def_before"] and r["def_after"] and r["vit_before"] == r["vit_after"]]
        exact = [x for x in ratios if 1.249 <= x <= 1.2501]
        self.assertEqual(len(exact), 9)
        self.assertIn(750, LEFT_OUT)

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
        Gravitation makes Darkness).
        """
        closed = {}
        for row in snapshot("skillchains"):
            closed.setdefault(row["spell_id"], set()).add(row["closed"])
        self.assertEqual(closed[709], {288, 293})
        self.assertEqual(closed[714], {289, 297})

        blue = blue_spell_list()
        self.assertEqual((int(blue[709]["primary_sc"]), int(blue[709]["secondary_sc"])), (SKILLCHAIN["FUSION"], 0))
        self.assertEqual((int(blue[714]["primary_sc"]), int(blue[714]["secondary_sc"])),
                         (SKILLCHAIN["GRAVITATION"], SKILLCHAIN["REVERBERATION"]))


class Scripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spells = spell_list()
        cls.blue = blue_spell_list()
        cls.dat = dat()
        names = [cls.spells[s]["name"] for s in sorted(CHECKED) if s in cls.spells]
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
        for spell_id in sorted(CHECKED):
            with self.subTest(spell=spell_id):
                self.assertIn(spell_id, self.spells)
                self.assertIn("returned", self.facts_of(spell_id))

    def test_damage_kind_and_hits(self):
        """
        A spell without an element in the DAT (its retail damage shows hit distortion) is
        physical, with as many hits as its help text says and the skillchain properties of its
        blue_spell_list row; any other damage spell deals damage of its DAT element.
        """
        for spell_id in sorted(CHECKED):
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
                elif kind in ("magical", "draining", "breath"):
                    element = DAT_ELEMENT[d["element"]]
                    self.assertEqual(facts["damageType"][0][0], element)

    def test_added_effects_are_the_help_texts(self):
        """
        The added effects a script gives are those its help text names; so are a dispel, a steal
        (Osmosis), the removal of an ailment (Winds of Promyvion), a TP reduction (Reaving Wind),
        an HP drain to the caster (Bloodrake) and the caster's HP set to 1 (Final Sting).
        """
        for spell_id in sorted(CHECKED):
            facts = self.facts_of(spell_id)
            d = self.dat[spell_id]
            given = {v[0] for v in facts.get("addedEffect", [])}
            with self.subTest(spell=spell_id, name=d["name"]):
                self.assertEqual(given, help_effects(d["help"]))
                self.assertEqual("dispel" in facts, "Dispel" in d["help"])
                self.assertEqual("steal" in facts, "beneficial status effect" in d["help"])
                self.assertEqual("erase" in facts, "Removes one detrimental" in d["help"])
                self.assertEqual("delTP" in facts, "Reduces TP" in d["help"])
                self.assertNotIn("setTP", facts)
                self.assertEqual("addHP" in facts, "HP Drain" in d["help"])
                self.assertEqual(facts.get("setHP"), [["caster", "1"]] if "Reduces HP to 1" in d["help"] else None)

    def test_effects_last_as_long_as_in_retail(self):
        """
        Each status effect retail captures show from these spells (snapshots/effects.json) is
        the one the script gives, and lasts between the 10th and 90th percentile seen (1 s slack;
        a resist or gear only changes it from there).
        """
        ids = status_ids()
        checked = 0
        for row in snapshot("effects") + snapshot("effects_left") + snapshot("buff_durations_left"):
            spell_id = row["spell_id"]
            if spell_id not in CHECKED or (row.get("named") and not row.get("own_cast") and spell_id == 710):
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
        self.assertGreaterEqual(checked, 18)

    def test_buff_status_effect_column(self):
        """spell_list.status_effect of a buff is what its script returns, the effect retail names (230)."""
        ids = status_ids()
        named = {}
        for row in snapshot("results") + snapshot("results_left"):
            if row["message"] == 230 and row["spell_id"] in CHECKED:
                named[row["spell_id"]] = row["value_max"]
        self.assertEqual(set(named), {700, 710, 745, 674, 685, 737})
        for spell_id, status in named.items():
            facts = self.facts_of(spell_id)
            with self.subTest(spell=spell_id):
                self.assertEqual(ids[facts["returned"][0][0]], status)
                self.assertEqual(self.spells[spell_id]["status_effect"], f"@EFFECT_{facts['returned'][0][0]}")

    def test_enfeebles_are_the_retail_effect(self):
        """An enfeeble retail names (237) is the effect the script gives: Demoralizing Roar, Absolute Terror."""
        ids = status_ids()
        named = {}
        for row in snapshot("results") + snapshot("results_left"):
            if row["message"] == 237 and row["spell_id"] in SCRIPTED:
                named[row["spell_id"]] = (row["value_max"], row["lens_url"])
        self.assertEqual(set(named), {659, 738})
        for spell_id, (status, lens_url) in named.items():
            with self.subTest(spell=spell_id):
                self.assertEqual(ids[self.facts_of(spell_id)["enfeeble"][0][0]], status, lens_url)



# Enabled spells whose learn-from TP move no LSB monster uses, and why. Every retail user
# (snapshots/mob_skill_users.json) is in LSB under the same name; the moves are missing on the
# LSB side, so giving them to these monsters is a change of its own.
YANTHU = (
    "Walk of Echoes' Scorched_Yanthu (5306), Glaciated_Yanthu (5307), Electrified_Yanthu (5308) and "
    "Entombed_Yanthu (5309), Escalent (mob_groups 67, zone 264), Staumarth (4817, Moh Gates), "
    "Wooded_Ungeweder (4738, Yahse Hunting Grounds; retail truncates it to WoodedUngewede) and "
    "Ancestral_Rage (6941, Cirdas Caverns) use skill lists 100 to 105, which have no rows in "
    "sql/mob_skill_lists.sql and are shared by about 320 mob entries; "
)
NO_MOB_USER = {
    709: "2916: retail users Dazbog (caedarva_mire 6124, throne_room 6118), Temenos Meeble and "
         "Harried_Meeble (mob_pools 7674) are in LSB, all of species meeble; Dazbog fought twice in "
         "one capture, below the evidence rule of tools/mogsafe/changes/mob_data/tp_moves/gen.py, and "
         "no capture shows another meeble using it, so the species list is not given it",
    **{spell_id: YANTHU + reason for spell_id, reason in {
        719: "mob_skills row 2735 is commented out and has no mob skill script",
        725: "mob_skills row 2736 is commented out and has no mob skill script",
        720: "mob_skills row 2737 is commented out and has no mob skill script",
        726: "mob_skills row 2738 is commented out and has no mob skill script",
        721: "mob_skills row 2739 has no mob skill script (anvil_lightning.lua)",
        727: "mob_skills row 2740 has no mob skill script (silent_storm.lua)",
        722: "mob_skills row 2741 is commented out and has no mob skill script",
        728: "mob_skills row 2742 is commented out and has no mob skill script",
    }.items()},
}

# Damage spells whose amount for spell_damage.lua's ungeared level 99 caster is outside the
# amounts retail players dealt (10th percentile to largest, snapshots/magnitudes.json). Their fTP
# and D values are LSB's convention (rending_deluge.lua, or the physical script each names), not
# retail's. Gear does not explain the gap: a level 99 blue mage with every armor slot empty and
# INT 83 dealt 849 with Entomb (https://lens.sruon.dev/c/-f9dOO59wx2c#packet=3420), where the
# reference caster deals 133. A fit needs what no capture holds: the target's INT and magic
# defense, the caster's blue magic skill, weapon magic attack and set-spell traits.
OUTSIDE_RETAIL = {
    701, 702, 703, 704, 706, 707, 708, 709, 712, 713, 714, 715, 716, 717, 719, 720, 721, 722, 725, 727, 728,
}

ELEMENT_IDS = {}


def element_ids():
    if not ELEMENT_IDS:
        text = (REPO / "sql/spell_list.sql").read_text()
        ELEMENT_IDS.update({k: int(v) for k, v in re.findall(r"^SET @ELEMENT_(\w+)\s*=\s*(\d+);", text, re.M)})
    return ELEMENT_IDS


def run_with_bluemagic(spell_ids, resist=1, **case):
    """{script name: [(fact, values...)]} from spell_damage.lua, which loads the real bluemagic.lua."""
    luajit = shutil.which("luajit")
    if luajit is None:
        raise unittest.SkipTest("luajit is not installed")

    spells, ids = spell_list(), element_ids()
    args = []
    for spell_id in spell_ids:
        row = spells[spell_id]
        args += [f"scripts/actions/spells/blue/{row['name']}.lua", str(spell_id), str(ids[row["element"][len("@ELEMENT_"):]])]

    output = subprocess.run(
        [luajit, str(HERE / "spell_damage.lua"), *args],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
        env={"RESIST": str(resist), "PATH": "/usr/bin:/bin", **{k.upper(): str(v) for k, v in case.items()}},
    ).stdout

    facts = {}
    for line in output.splitlines():
        script, fact, *values = line.split(" ")
        facts.setdefault(script, []).append((fact, *values))
    return facts


def facts_of_case(spell_id, **case):
    """{fact: [values]} of one spell run with the real bluemagic.lua in the given case."""
    name = spell_list()[spell_id]["name"]
    facts = {}
    for fact, *values in run_with_bluemagic([spell_id], **case).get(name, []):
        facts.setdefault(fact, []).append(values)
    return facts


class PlayerBounds(unittest.TestCase):
    """
    blu-left-1217 review: scripts that copied a monster's or another job's mechanics without the
    bounds LSB's player spells keep. Each case runs the script with the real bluemagic.lua.
    """

    def test_mortal_ray_gives_no_effect_on_monsters(self):
        """Retail: 131 of 131 Mortal Ray results on monsters are "no effect" (75)."""
        facts = facts_of_case(686, target_mob=1)
        self.assertNotIn("status", facts)
        self.assertEqual(facts["msg"], [["MAGIC_NO_EFFECT"]], "https://lens.sruon.dev/c/01YpYj8jfG7p#packet=2572")

    def test_shields_without_a_player_potency_are_left_out(self):
        """
        Pyric Bulwark (741) and Magic Barrier (668) had the monster power 1 (all physical or all
        magic damage nullified). No capture shows a player's shield absorbing or reducing
        damage, so both stay disabled with no script.
        """
        spells = spell_list()
        for spell_id, name in ((741, "pyric_bulwark"), (668, "magic_barrier")):
            with self.subTest(spell=spell_id):
                self.assertIn(spell_id, LEFT_OUT)
                self.assertNotIn(spell_id, spells)
                self.assertFalse((REPO / f"scripts/actions/spells/blue/{name}.lua").exists())

    def test_reaving_wind_rolls_a_resist_and_scales_the_reduction(self):
        """As feather_tickle.lua: no effect at 0 TP, a resist below 0.5 does nothing, else TP falls by 1500 times the resist rate."""
        zero = facts_of_case(684, target_tp=0)
        self.assertEqual(zero["msg"], [["MAGIC_NO_EFFECT"]])
        self.assertNotIn("setTP", zero)
        self.assertNotIn("delTP", zero)

        resisted = facts_of_case(684, resist=0.25, target_tp=2000)
        self.assertEqual(resisted["msg"], [["MAGIC_RESIST"]])
        self.assertNotIn("setTP", resisted)
        self.assertNotIn("delTP", resisted)

        half = facts_of_case(684, resist=0.5, target_tp=2000)
        self.assertEqual(half["delTP"], [["750"]])
        self.assertEqual(half["msg"], [["MAGIC_TP_REDUCE"]])
        self.assertNotIn("setTP", half)

    def test_bloodrake_drains_no_more_than_the_target_has(self):
        """As useDrainSpell: the drain is between 0 and the target's HP."""
        facts = facts_of_case(743, target_hp=5)
        self.assertGreater(int(facts["amount"][0][0]), 5)
        self.assertEqual(facts["addHP"], [["5"]])

    def test_orcish_counterstance_does_not_halve_defense(self):
        """
        The core halves defense for Counterstance with sub id 0 (battle_entity.cpp, the monk
        ability). Orcish Counterstance gives it with sub id 696 (xi.magic.spell.ORCISH_COUNTERSTANCE),
        which keeps the counter rate (counterstance.lua) and not the defense loss, which no retail
        capture shows.
        """
        core = (REPO / "src/map/entities/battle_entity.cpp").read_text()
        self.assertIn("HasStatusEffect(xi::StatusEffect::Counterstance, 0)", core)
        enum = (REPO / "scripts/enum/magic.lua").read_text()
        self.assertRegex(enum, r"ORCISH_COUNTERSTANCE\s*=\s*696,")
        facts = facts_of_case(696)
        self.assertEqual(facts["status"][0][0], "COUNTERSTANCE")
        self.assertEqual(facts["subType"], [["ORCISH_COUNTERSTANCE"]])

    def test_final_sting_needs_a_hit(self):
        """
        A miss deals nothing and leaves the caster's HP; a hit deals half the caster's HP
        (99999 here, pDIF 1) and sets it to 1.
        """
        missed = facts_of_case(665, hit_rate=0)
        self.assertEqual(missed["amount"], [["0"]])
        self.assertNotIn("setHP", missed)
        self.assertEqual(missed["msg"], [["MAGIC_FAIL"]])

        landed = facts_of_case(665, hit_rate=1)
        self.assertEqual(landed["amount"], [["49999"]])
        self.assertEqual(landed["setHP"], [["1"]])


class RealBlueMagic(unittest.TestCase):
    """The scripts run with LSB's own scripts/globals/bluemagic.lua (spell_damage.lua)."""

    def test_amounts_against_retail(self):
        spells = spell_list()
        damage = [s for s in sorted(ENABLED) if int(spells[s]["message"]) in (2, 227)]
        facts = run_with_bluemagic(damage)

        retail = {}
        for row in snapshot("magnitudes"):
            if row["message"] in (2, 252, 264, 227) and row["value_max"] > 0:
                low, high = retail.get(row["spell_id"], (float("inf"), 0))
                retail[row["spell_id"]] = (min(low, row["value_q"][0]), max(high, row["value_max"]))
        # Atramentous Libations: no player cast was captured; two drains by a monster (results.json).
        drains = [r for r in snapshot("results") if r["spell_id"] == 718 and r["message"] == 227]
        retail[718] = (drains[0]["value_min"], drains[0]["value_max"])

        compared, outside = 0, set()
        for spell_id in damage:
            if spell_id not in retail:
                continue
            amount = int(dict(facts[spells[spell_id]["name"]])["amount"])
            low, high = retail[spell_id]
            if not low <= amount <= high:
                outside.add(spell_id)
            compared += 1

        self.assertEqual(outside, OUTSIDE_RETAIL)
        self.assertNotIn(718, outside)
        self.assertGreater(compared, 20)

    def test_new_damage_scripts_run_with_the_real_helpers(self):
        """
        Each damage script of SCRIPTED runs with LSB's own bluemagic.lua and deals damage at the
        reference caster: the parameters it hands the real helpers are complete.
        """
        spells = spell_list()
        damage = [s for s in sorted(SCRIPTED) if int(spells[s]["message"]) in (2, 227)]
        self.assertEqual(len(damage), 18)
        facts = run_with_bluemagic(damage)
        for spell_id in damage:
            with self.subTest(spell=spell_id):
                amounts = [v[0] for f, *v in facts[spells[spell_id]["name"]] if f == "amount"]
                self.assertGreater(int(amounts[0]), 0)

    def test_drain_is_the_fitted_amount(self):
        """Atramentous Libations: 46 (floor(424 * 0.11)) times dmgMultiplier 15, inside 657 to 723."""
        facts = run_with_bluemagic([718])
        self.assertEqual(dict(facts["atramentous_libations"])["amount"], "690")

    def test_doom_is_not_shortened_by_a_resist(self):
        """
        At a resist rate of 0.5, Cruel Joke's Doom keeps its 63 s (a shorter Doom kills sooner),
        while Blistering Roar's Terror is halved, so the resist rate does reach the helper.
        """
        facts = run_with_bluemagic([751, 746], resist=0.5)
        statuses = {s: [v for f, *v in facts[s] if f == "status"] for s in ("cruel_joke", "blistering_roar")}
        self.assertEqual(statuses["cruel_joke"], [["DOOM", "63"]])
        self.assertEqual(statuses["blistering_roar"], [["TERROR", "22"]])

    def test_no_other_new_script_gives_a_harmful_ending_effect(self):
        """
        Doom is the only effect whose end harms its target; only Cruel Joke and Mortal Ray give
        it, and both keep its full duration (fixedDuration).
        """
        givers = set()
        for spell_id in CHECKED:
            text = (REPO / f"scripts/actions/spells/blue/{spell_list()[spell_id]['name']}.lua").read_text()
            if "xi.effect.DOOM" in text:
                givers.add(spell_id)
                self.assertIn("params.fixedDuration   = true", text)
        self.assertEqual(givers, {751, 686})

    def test_uproot_removes_erasable_effects_and_the_na_ailments(self):
        """
        Retail captures cannot settle which ailments Uproot removes (its only captured casts are
        a monster's, whose status list no capture shows). It removes what Erase removes and every
        effect the -na spells remove, Doom left out: these are read from the -na scripts.
        """
        na = set()
        for name in ("poisona", "paralyna", "blindna", "silena", "stona", "viruna", "cursna"):
            na.update(re.findall(r"xi\.effect\.([A-Z_]+)", (REPO / f"scripts/actions/spells/white/{name}.lua").read_text()))
        na.discard("DOOM")

        facts = run_with_bluemagic([747])["uproot"]
        self.assertIn(("erased", "caster"), facts)
        self.assertEqual({v[0] for f, *v in facts if f == "removed"}, na)


class MobSkills(unittest.TestCase):
    def test_every_enabled_spell_can_be_learned(self):
        """
        Its mob_skill_id is an active sql/mob_skills.sql row with a script, used by at least one
        sql/mob_skill_lists.sql row; NO_MOB_USER lists the exceptions, which must still be ones.
        """
        skills = {}
        for line in (REPO / "sql/mob_skills.sql").read_text().splitlines():
            match = re.match(r"^INSERT INTO `mob_skills` VALUES \((\d+),\d+,'([a-z0-9_]+)'", line)
            if match:
                skills[int(match.group(1))] = match.group(2)
        listed = {int(m) for m in re.findall(r"^INSERT INTO `mob_skill_lists` VALUES \('[^']*',\d+,(\d+)\);",
                                             (REPO / "sql/mob_skill_lists.sql").read_text(), re.M)}
        scripts = {p.stem for p in (REPO / "scripts/actions/mobskills").glob("*.lua")}

        blue = blue_spell_list()
        unlearnable = set()
        for spell_id in sorted(ENABLED):
            skill = int(blue[spell_id]["mob_skill_id"])
            if skill not in skills or skills[skill] not in scripts or skill not in listed:
                unlearnable.add(spell_id)
        self.assertEqual(unlearnable, set(NO_MOB_USER))

    def test_enabled_mob_skills_are_retail(self):
        """Thrashing Assault, Sweeping Gouge and Crashing Thunder: animation and knockback as captured."""
        rows = {}
        for line in (REPO / "sql/mob_skills.sql").read_text().splitlines():
            match = re.match(r"^INSERT INTO `mob_skills` VALUES \((\d+),(\d+),'[a-z_]+',(\d+),[^,]+,[^,]+,\d+,\d+,\d+,\d+,\d+,(\d+),", line)
            if match:
                rows[int(match.group(1))] = (int(match.group(2)), int(match.group(3)), int(match.group(4)))

        retail = {}
        for row in snapshot("mob_skill_results"):
            animations, targets, knockback = retail.get(row["skill_id"], (set(), 0, 0))
            retail[row["skill_id"]] = (animations | set(row["animations"]), max(targets, row["max_targets"]),
                                       max([knockback, *row["knockback_values"]]))
        self.assertEqual(set(retail), {2916, 3131, 3072})
        for skill, (animations, targets, knockback) in retail.items():
            with self.subTest(skill=skill):
                animation, aoe, row_knockback = rows[skill]
                self.assertEqual({animation}, animations)
                self.assertEqual(aoe > 0, targets > 1)
                self.assertEqual(row_knockback, knockback)

    def test_animations_are_stored_as_retail_sends_them(self):
        """
        The server packs mob_anim_id unchanged into the 12-bit animation field of 0x028
        (src/map/packets/s2c/0x028_battle2.cpp, packBitsBE(..., result.animation, ..., 12)), so
        a row must hold what retail sends. Before blu-left-1217, 168 captured moves were stored as
        retail less 2048 (Subduction 2930: 41, retail 2089), and 12 more without a capture in
        the same runs (2983 to 2985, 3283, 3284, 3286, 3631, 3635, 3636,
        3666, 3676, 3680).

        - No captured move (snapshots/mob_skill_animations.json: retail's most frequent animation
          of each move) is stored as that value less 2048.
        - No move without a capture is stored 2048 off the run of its neighbours: rows at most two
          ids apart whose id less animation differs by exactly 2048. A captured move is left out
          of this rule (Meeble Warble 3974, stored 35, retail 467, sits beside 2048-off rows).
        """
        rows = {}
        for line in (REPO / "sql/mob_skills.sql").read_text().splitlines():
            match = re.match(r"^INSERT INTO `mob_skills` VALUES \((\d+),(\d+),'([^']+)'", line)
            if match:
                rows[int(match.group(1))] = (int(match.group(2)), match.group(3))
        self.assertGreater(len(rows), 2600)

        retail = snapshot("mob_skill_animations")
        captured = {row["skill_id"] for row in retail}
        self.assertGreater(len([r for r in retail if r["animation"] >= 2048]), 600)
        for row in retail:
            if row["skill_id"] in rows:
                with self.subTest(skill=row["skill_id"], name=rows[row["skill_id"]][1]):
                    self.assertNotEqual(rows[row["skill_id"]][0], row["animation"] - 2048, row["lens_url"])

        ids = sorted(rows)
        for a, b in zip(ids, ids[1:]):
            if b - a <= 2 and not ({a, b} <= captured):
                with self.subTest(skills=(a, b)):
                    self.assertNotEqual(abs((a - rows[a][0]) - (b - rows[b][0])), 2048, (rows[a], rows[b]))

    def test_retail_users_of_the_exceptions(self):
        """The TP moves of NO_MOB_USER have retail users (snapshots/mob_skill_users.json)."""
        users = {row["skill_id"] for row in snapshot("mob_skill_users")}
        blue = blue_spell_list()
        for spell_id in NO_MOB_USER:
            self.assertIn(int(blue[spell_id]["mob_skill_id"]), users)


if __name__ == "__main__":
    unittest.main()

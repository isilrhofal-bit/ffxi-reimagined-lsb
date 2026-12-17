#!/usr/bin/env python3
"""
Checks blu-learn-1217 against retail captures (snapshots/*.json, queries.toml says what each
holds):

- LearnMoves: the TP moves blue magic 709 and 719 to 728 are learned from are active
  sql/mob_skills.sql rows with retail's animation, area and ready time, and scripts whose
  element and added effect are retail's; only the monsters retail shows using them have them.
- Animations: every captured TP move for which retail sends one animation is stored with it.
- OtherSpells: the active spell_list rows outside blue magic that had no script: a script where
  retail settles the spell's effect and duration, or a reason.

mobskill_effects.lua runs the real mob skill scripts under luajit, without the map server or the
database. No test opens a database connection.

    python3 -I tools/mogsafe/changes/blue_learn_1217/test_blue_learn.py
"""

import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
DAT = REPO / "tools/mogsafe/changes/blue_spells_1217/dat_spells.json"

# Blue magic spell: the TP move it is learned from (sql/blue_spell_list.sql).
LEARN_FROM = {709: 2916, 719: 2735, 725: 2736, 720: 2737, 726: 2738, 721: 2739, 727: 2740, 722: 2741, 728: 2742}

# The retail users (learn_users: their 0x00E names, cut to 15 characters, and zone) as the LSB
# templates they are: {(zone folder, template): retail name}.
USERS = {
    ("walk_of_echoes", "Scorched_Yanthu"): ("ScorchedYanthu", {182}),
    ("walk_of_echoes", "Glaciated_Yanthu"): ("GlaciatedYanth", {182}),
    ("walk_of_echoes", "Electrified_Yanthu"): ("ElectrifiedYan", {182}),
    ("walk_of_echoes", "Entombed_Yanthu"): ("EntombedYanthu", {182}),
    ("moh_gates", "Staumarth"): ("Staumarth", {269}),
    ("yahse_hunting_grounds", "Wooded_Ungeweder"): ("WoodedUngewede", {260}),
    ("cirdas_caverns", "Ancestral_Rage"): ("AncestralRage", {270}),
    ("caedarva_mire", "Dazbog"): ("Dazbog", {79}),
    ("qufim_island", "Dazbog_Qufim"): ("Dazbog", {126}),
    ("throne_room", "Dazbog"): ("Dazbog", {165}),
    ("gwora_corridor", "Dazbog_Gwora_Corridor"): ("Dazbog", {278}),
    ("gwora_throne_room", "Dazbog_Gwora_Throne"): ("Dazbog", {299}),
    ("gwora_throne_room", "Dazbog_Gwora_Throne_2"): ("Dazbog", {299}),
    ("temenos", "Temenos_Meeble"): ("TemenosMeeble", {37}),
    ("ruhotz_silvermines", "Harried_Meeble"): ("HarriedMeeble", {93}),
}

# Retail users left without the moves, and why.
USERS_LEFT_OUT = {
    "Escalent": "Yorcia Weald [U] (264): its spawns have no template (data/zones/yorcia_weald_u/mobs.yaml "
                "gives only a script) and its mob_groups row 67 has pool 0, so there is no skill list to give",
}

# Moves the users used in retail that this tree cannot run, and why. A skill list holds what
# retail shows the monster using, less these.
NOT_RUNNABLE = {
    694: "Invincible, a job two-hour ability: LSB gives those through the job, not the list",
    2915: "meeble_warble: row commented out, no script",
    2917: "drill_claw: row commented out",
    2918: "puncturing_frenzy: row commented out, no script",
    2951: "slice_n_dice: no script",
    3152: "shining_salvo: no script",
    3153: "palling_salvo: no script",
    3154: "cathartic_caper: no script",
    3155: "bewailing_wake: no script",
    4264: "meeble_warble: row commented out, no script",
    4265: "dazbogs_dirge: row commented out, no script",
    4266: "dazbogs_frenzy: row commented out, no script",
}

# The skill lists the users had before: species lists of the elementals, with no rows, shared
# by about 320 mob entries. They must stay without these moves.
SHARED_LISTS = {100, 101, 102, 103, 104, 105}

# The added effect each move gives: retail's most frequent status from it (learn_effects), or
# none. Scouring Spate (2738) gave no status in 96 results on recording characters, although the
# spell's help text names Attack Down.
DAT_ELEMENT = {0: "FIRE", 1: "ICE", 2: "WIND", 3: "EARTH", 4: "THUNDER", 5: "WATER", 6: "LIGHT", 7: "DARK", 15: "NONE"}


def snapshot(name):
    data = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def status_ids():
    text = (REPO / "data/status_effects.yaml").read_text()
    return {name.upper(): int(i) for name, i in re.findall(r"^  ([a-z0-9_]+):\n    id: (\d+)", text, re.M)}


def mob_skills():
    """{id: {column: value}} of the active rows."""
    rows = {}
    pattern = re.compile(
        r"^INSERT INTO `mob_skills` VALUES \((\d+),(\d+),'([a-z0-9_]+)',(\d+),([\d.]+),([\d.]+),(\d+),(\d+),(\d+),"
    )
    for line in (REPO / "sql/mob_skills.sql").read_text().splitlines():
        match = pattern.match(line)
        if match:
            g = match.groups()
            rows[int(g[0])] = {
                "animation": int(g[1]), "name": g[2], "aoe": int(g[3]), "radius": float(g[4]),
                "distance": float(g[5]), "prepare": int(g[7]),
            }
    return rows


def skill_lists():
    """{list id: {mob skill id}}."""
    lists = {}
    for list_id, skill in re.findall(r"^INSERT INTO `mob_skill_lists` VALUES \('[^']*',(\d+),(\d+)\);",
                                     (REPO / "sql/mob_skill_lists.sql").read_text(), re.M):
        lists.setdefault(int(list_id), set()).add(int(skill))
    return lists


def template_lists():
    """{(zone folder, template): skill_list_id} for every template in data/zones/*/mobs.yaml."""
    out = {}
    for path in sorted((REPO / "data/zones").glob("*/mobs.yaml")):
        current = None
        in_templates = False
        for line in path.read_text().splitlines():
            if re.match(r"^\S", line):
                in_templates = line.startswith("templates:")
                current = None
                continue
            if not in_templates:
                continue
            match = re.match(r"^  (\S[^:]*):\s*$", line)
            if match:
                current = match[1].strip("'\"")
                out[(path.parent.name, current)] = 0
                continue
            match = re.match(r"^    skill_list_id:\s*(\d+)", line)
            if match and current is not None:
                out[(path.parent.name, current)] = int(match[1])
    return out


def run_mobskills(names):
    """{script name: {fact: [values...]}} from mobskill_effects.lua."""
    luajit = shutil.which("luajit")
    if luajit is None:
        raise unittest.SkipTest("luajit is not installed")
    output = subprocess.run(
        [luajit, str(HERE / "mobskill_effects.lua"), *[f"scripts/actions/mobskills/{n}.lua" for n in names]],
        cwd=REPO, capture_output=True, text=True, timeout=60, check=True,
    ).stdout
    facts = {}
    for line in output.splitlines():
        script, fact, *values = line.split(" ")
        facts.setdefault(script, {}).setdefault(fact, []).append(values)
    return facts


class LearnMoves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = mob_skills()
        cls.results = {}
        for row in snapshot("learn_results"):
            cls.results.setdefault(row["skill_id"], []).append(row)

    def test_learn_from_is_the_blue_spell_list(self):
        """GetSpellByMonsterSkillId reads blue_spell_list.mob_skill_id: each spell names its move."""
        text = (REPO / "sql/blue_spell_list.sql").read_text()
        for spell_id, skill in LEARN_FROM.items():
            with self.subTest(spell=spell_id):
                self.assertRegex(text, rf"(?m)^INSERT INTO `blue_spell_list` VALUES \({spell_id},{skill},")

    def test_moves_are_active_with_a_script(self):
        for skill in sorted(LEARN_FROM.values()):
            with self.subTest(skill=skill):
                self.assertIn(skill, self.rows)
                self.assertTrue((REPO / f"scripts/actions/mobskills/{self.rows[skill]['name']}.lua").exists())

    def test_rows_are_retail(self):
        """
        Animation as retail sends it; an area move when retail hit more than one target, around the
        monster and reaching the farthest target retail hit (max_range, centre to centre); ready time within 100 ms of retail's median for the move's most
        frequent message.
        """
        for skill in sorted(LEARN_FROM.values()):
            rows = self.results[skill]
            row = self.rows.get(skill)
            with self.subTest(skill=skill):
                self.assertIsNotNone(row)
                self.assertEqual({row["animation"]}, {a for r in rows for a in r["animations"]}, rows[0]["lens_url"])
                self.assertEqual(row["aoe"] > 0, max(r["max_targets"] for r in rows) > 1)
                if row["aoe"] == 1:  # around the monster: getRadius() is the distance when the radius is 0
                    reach = row["radius"] if row["radius"] > 0 else row["distance"]
                    self.assertGreaterEqual(reach, max(r["max_range"] for r in rows))
                main = max(rows, key=lambda r: r["n"])
                self.assertLessEqual(abs(row["prepare"] - main["ready_ms_median"]), 100, main["lens_url"])

    def test_scripts_deal_the_spells_element_and_give_the_retail_effect(self):
        """
        A magical move of the element of the spell learned from it (the DAT), with the status
        retail saw most from it as its added effect, lasting between that status's median and 90th
        percentile (1 s slack). Thrashing Assault (2916) is physical, four hits, as the spell.
        """
        dat = {int(k): v for k, v in json.loads(DAT.read_text())["spells"].items()}
        ids = status_ids()
        effects = {}
        for row in snapshot("learn_effects"):
            if row["n"] > effects.get(row["skill_id"], {"n": 0})["n"]:
                effects[row["skill_id"]] = row
        facts = run_mobskills([self.rows[s]["name"] for s in LEARN_FROM.values() if s in self.rows])
        for spell_id, skill in sorted(LEARN_FROM.items()):
            name = self.rows[skill]["name"] if skill in self.rows else str(skill)
            with self.subTest(skill=skill, name=name):
                self.assertIn(name, facts)
                f = facts[name]
                self.assertEqual(f["check"], [["0"]])
                if skill == 2916:
                    self.assertEqual(f["kind"], [["physical"]])
                    self.assertEqual(f["numHits"], [["4"]])
                    continue
                self.assertEqual(f["kind"], [["magical"]])
                self.assertEqual(f["element"], [[DAT_ELEMENT[dat[spell_id]["element"]]]])
                given = {ids[v[0]]: float(v[3]) for v in f.get("addedEffect", [])}
                if skill not in effects:
                    self.assertEqual(given, {})
                    continue
                row = effects[skill]
                self.assertEqual(set(given), {row["status_id"]}, row["lens_url"])
                _, median, high = (v / 1000 for v in row["duration_ms"])
                self.assertGreaterEqual(given[row["status_id"]], median - 1, row["lens_url"])
                self.assertLessEqual(given[row["status_id"]], high + 1, row["lens_url"])

    def test_only_the_retail_users_have_the_moves(self):
        """
        Each user's skill list holds exactly the moves retail shows it using, less NOT_RUNNABLE; no
        other template has a list holding a learn-from move, and the shared lists stay empty.
        """
        lists = skill_lists()
        templates = template_lists()
        used = {}
        for row in snapshot("learn_users"):
            used.setdefault((row["mob_name"], row["zone_id"]), set()).add(row["skill_id"])
        for (zone, template), (name, zones) in USERS.items():
            with self.subTest(template=template, zone=zone):
                expected = set().union(*(used[(name, z)] for z in zones)) - set(NOT_RUNNABLE)
                self.assertIn((zone, template), templates)
                self.assertEqual(lists.get(templates[(zone, template)], set()), expected)

        moves = set(LEARN_FROM.values())
        holders = {key for key, list_id in templates.items() if lists.get(list_id, set()) & moves}
        self.assertEqual(holders, set(USERS))
        for list_id in SHARED_LISTS:
            self.assertEqual(lists.get(list_id, set()), set())

    def test_every_retail_user_is_given_or_left_out_with_a_reason(self):
        names = {row["mob_name"] for row in snapshot("learn_users")}
        self.assertEqual(names, {name for name, _ in USERS.values()} | set(USERS_LEFT_OUT))

    def test_not_runnable_moves_are_still_not_runnable(self):
        """NOT_RUNNABLE must stay true: each is a commented row, a row without a script, or a two-hour."""
        rows = self.rows
        scripts = {p.stem for p in (REPO / "scripts/actions/mobskills").glob("*.lua")}
        for skill in NOT_RUNNABLE:
            with self.subTest(skill=skill):
                self.assertTrue(skill == 694 or skill not in rows or rows[skill]["name"] not in scripts)


# TP moves whose animation retail sends per user, not per move (animations_by_user): the Meeble
# Warbles and the moves 3974 and 3975 of the Ambuscade and Domain Invasion monsters (Bozzetto,
# Blazenought, Frostnought) show each user's own move. One mob_skills row cannot hold that, so
# they stay as they are.
PER_USER = {3968, 3969, 3970, 3971, 3972, 3973, 3974, 3975}


# Rows held only by an avatar's 'Pet-<avatar>' skill list. A player's avatar sends its blood pacts
# from sql/pet_skills.sql, so nothing here sends these rows; they keep the values they had before
# blu-learn-1217, whose first animation pass set them from enemy Diabolos captures.
PET_LIST_ONLY = {1904: 142, 1906: 144, 1907: 145, 1908: 146}
# venom_shower_jugpet: only a jug pet uses the move, and it sends pet_skills 788's pet_anim_id.
JUG_PET_ROW = {3952: 1778}


def load_animations_module():
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(REPO))
    import mob_skill_animations  # noqa: E402

    return mob_skill_animations


class Animations(unittest.TestCase):
    """
    The server packs the animation unchanged into the 12-bit field of 0x028. A monster or trust
    sends mob_skills.mob_anim_id; a player's avatar or jug pet sends pet_skills.pet_anim_id
    (pet_entity.cpp). A row must hold what retail sends for the kind of user that sends it here.
    """

    @classmethod
    def setUpClass(cls):
        cls.rows = mob_skills()
        cls.module = load_animations_module()
        cls.served = cls.module.served_by()
        cls.captures = cls.module.captured_animations()
        cls.pet_skills = {}
        for line in (REPO / "sql/pet_skills.sql").read_text().splitlines():
            match = re.match(r"^INSERT INTO `pet_skills` VALUES \((\d+),(\d+),(\d+),'(\w+)'", line)
            if match:
                cls.pet_skills[int(match[1])] = (int(match[2]), int(match[3]), match[4])
        cls.by_skill = {}
        for row in snapshot("animations_by_user"):
            cls.by_skill.setdefault(row["skill_id"], {}).setdefault(row["anim"], []).append(row)

    def one(self, move, enemy):
        values = self.captures.get((move, enemy), {})
        return next(iter(values.items())) if len(values) == 1 else (None, None)

    def test_who_sends_the_reviewed_rows(self):
        """The facts the rule rests on, read from the tree without the module."""
        lists = (REPO / "sql/mob_skill_lists.sql").read_text()
        for move in PET_LIST_ONLY:
            holders = set(re.findall(rf"(?m)^INSERT INTO `mob_skill_lists` VALUES \('([^']*)',(\d+),{move}\);", lists))
            self.assertEqual(holders, {("Pet-Diabolos", "380")})
            self.assertEqual(self.served[move], {"pet_list"})
        self.assertRegex((REPO / "sql/pet_list.sql").read_text(), r"VALUES \(16,'Diabolos',4590,")
        avatar = (REPO / "scripts/zones/Mine_Shaft_2716/mobs/Fantoccini_Avatar.lua").read_text()
        for move, name in ((869, "WHISPERING_WIND"), (871, "AERIAL_ARMOR")):
            self.assertIn(f"xi.mobSkill.{name},", avatar)
            self.assertIn("enemy", self.served[move])
        self.assertEqual(self.served[2745], {"player_pet"})  # heat_capacitor, an automaton attachment
        self.assertEqual(self.pet_skills[788][:1], (3952,))
        self.assertNotIn(3952, self.served)

    def test_rows_hold_what_their_senders_send(self):
        """
        Every captured move (snapshots/animations_by_kind, all of retail's TP moves): a row an
        enemy sends here holds the one animation retail's enemies send; a pet_skills row holds the
        one animation retail's players' pets and trusts send for its move.
        """
        moves = {move for move, _ in self.captures}
        self.assertGreater(len(moves), 3000)
        for move in sorted(moves):
            anim, url = self.one(move, True)
            if move in self.rows and "enemy" in self.served.get(move, set()) and anim is not None:
                with self.subTest(move=move, name=self.rows[move]["name"]):
                    self.assertEqual(self.rows[move]["animation"], anim, url)
            anim, url = self.one(move, False)
            for pet_skill, (mob_skill, pet_anim, name) in self.pet_skills.items():
                if mob_skill == move and anim is not None:
                    with self.subTest(pet_skill=pet_skill, name=name):
                        self.assertEqual(pet_anim, anim, url)

    def test_rows_nothing_here_sends_keep_their_value(self):
        for move, value in {**PET_LIST_ONLY, **JUG_PET_ROW}.items():
            with self.subTest(move=move, name=self.rows[move]["name"]):
                self.assertEqual(self.rows[move]["animation"], value)

    def test_the_module_sets_no_row_from_another_kind_of_user(self):
        pet_moves = {}
        for pet_skill, (mob_skill, _, _) in self.pet_skills.items():
            pet_moves.setdefault(mob_skill, []).append({"pet_skill_id": pet_skill})
        mob, _ = self.module.plan(self.captures, self.served, pet_moves)
        for move in mob:
            self.assertNotEqual(self.served.get(move), {"pet_list"}, move)
        self.assertNotIn(3952, mob)

    def test_per_user_moves_are_the_ones_left(self):
        self.assertEqual({s for s, anims in self.by_skill.items() if len(anims) > 1}, PER_USER)


class FakeSnapshot:
    def __init__(self, rows):
        self.rows = rows

    def records(self):
        return self.rows


class FakeChange:
    def __init__(self, tables):
        self.tables = tables

    def load(self, name):
        return FakeSnapshot(self.tables[name])


class HandLists(unittest.TestCase):
    """
    tools/mogsafe/changes/mob_data/tp_moves/gen.py must leave a subject on a fork list made by
    hand (60900 to 60905 here). It reads a subject's list from its gap snapshot, taken before the
    hand list existed, so a strong new move for such a subject built a new list from the old one
    and repointed the template off the hand list, losing the hand list's moves.
    """

    def test_a_strong_new_move_does_not_move_a_subject_off_its_hand_list(self):
        sys.path.insert(0, str(REPO))
        from tools.mogsafe.changes.mob_data.tp_moves import gen

        tree = gen.Tree()
        self.assertEqual(tree.templates[("caedarva_mire", "Dazbog")]["skill_list"], 60905)
        gap = {
            "gap_id": "tp_move/79/Dazbog/2735", "kind": "retail_tp_move", "zone_id": 79, "subject": "Dazbog",
            "item": "Searing Tempest (2735)", "lsb_says": "no skill list", "nm": 0,
        }
        change = FakeChange({
            "tp_gaps": [gap],
            "subject_fights": [{"lsb_zone": 79, "subject": "Dazbog", "tp_fights": 20, "skill_list": 0}],
            "subject_moves": [{"lsb_zone": 79, "subject": "Dazbog", "move": 2735, "fights": 20, "captures": 4}],
            "move_names": [{"id": 2735, "name": "Searing Tempest"}],
        })
        result = gen.plan(change, tree)
        self.assertEqual(result["new"], {})
        self.assertEqual(result["add"], {})
        self.assertEqual([u[:2] for u in result["unchanged"]], [("tp_move/79/Dazbog/2735", "hand_list")])


# Active sql/spell_list.sql spells with a script from blu-learn-1217, and the folder it is in.
OTHER_SCRIPTED = {
    446: "songs", 447: "songs", 448: "songs", 449: "songs", 450: "songs", 451: "songs", 452: "songs", 453: "songs",
    856: "black",
}

NOBODY = "no retail capture; no job can learn it (jobs all 0) and no mob or trust spell list holds it"
# Active spells left without a script, and why.
OTHER_LEFT = {
    32: NOBODY, 42: NOBODY, 223: NOBODY, 224: NOBODY, 228: NOBODY, 229: NOBODY, 244: NOBODY, 265: NOBODY,
    375: NOBODY, 384: NOBODY, 385: NOBODY, 411: NOBODY, 413: NOBODY, 416: NOBODY,
    417: "Moogle Rhapsody: retail shows its March (214) from trusts, but no job can learn it and no mob "
         "or trust spell list holds it, so nothing in LSB casts it; its potency shows in no packet",
    418: "Protected Aria: retail shows its Aria (213) from trusts, but no job can learn it and no mob or "
         "trust spell list holds it, so nothing in LSB casts it; its potency shows in no packet",
    308: "Animus Augeo: retail settles Enmity Boost (289) for 180 s, but not how much enmity it adds, and "
         "no LSB spell gives Enmity Boost by this rule to follow",
    309: "Animus Minuo: retail settles Pax (171) for 180 s, but not how much enmity it removes, and no "
         "LSB spell gives Pax to follow",
    495: "Adloquium: retail settles Regain (170) for 180 s, but not the TP per tick, and no LSB spell "
         "gives Regain to follow",
}
SPELL_COLUMNS = [
    "spellid", "name", "jobs", "group", "family", "element", "zonemisc", "validTargets", "skill",
    "mpCost", "castTime", "recastTime", "message", "magicBurstMessage", "animation", "animationTime",
    "AOE", "base", "multiplier", "CE", "VE", "requirements", "spell_range", "radius", "content_tag",
    "status_effect", "status_effect_tier",
]
# A buff's duration counts in captures from the action packet, which retail sends about 1.3 s
# before the effect starts (Endark II 178.7 s, Animus Augeo 178.5 s, both 180 s spells).
SLACK = 2


def spell_list():
    rows = {}
    for line in (REPO / "sql/spell_list.sql").read_text().splitlines():
        match = re.match(r"^INSERT INTO `spell_list` VALUES \((.*)\);", line)
        if match:
            values = [v.strip().strip("'") for v in re.findall(r"'[^']*'|[^,]+", match.group(1))]
            rows[int(values[0])] = dict(zip(SPELL_COLUMNS, values))
    return rows


def run_spells(paths):
    """{script name: {fact: [values...]}} from spell_scripts.lua."""
    luajit = shutil.which("luajit")
    if luajit is None:
        raise unittest.SkipTest("luajit is not installed")
    output = subprocess.run([luajit, str(HERE / "spell_scripts.lua"), *paths], cwd=REPO, capture_output=True,
                            text=True, timeout=60, check=True).stdout
    facts = {}
    for line in output.splitlines():
        script, fact, *values = line.split(" ")
        facts.setdefault(script, {}).setdefault(fact, []).append(values)
    return facts


class OtherSpells(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spells = spell_list()
        cls.scripts = {p.stem for p in (REPO / "scripts/actions/spells").rglob("*.lua")}
        cls.named = {}
        for row in snapshot("other_spell_results"):
            if row["message"] in (230, 266):
                cls.named.setdefault(row["spell_id"], set()).add(row["value_max"])
        cls.durations = {}
        for row in snapshot("other_spell_effects"):
            if row["own_cast"]:
                cls.durations[row["spell_id"]] = row

    def test_every_active_spell_has_a_script_or_a_reason(self):
        """What else shares the cause: no active row without a script is unlisted."""
        missing = {i for i, s in self.spells.items() if s["name"] not in self.scripts}
        self.assertEqual(missing, set(OTHER_LEFT))
        for spell_id in OTHER_SCRIPTED:
            self.assertIn(self.spells[spell_id]["name"], self.scripts)

    def test_left_spells_have_their_reason(self):
        lists = (REPO / "sql/mob_spell_lists.sql").read_text()
        captured = {row["spell_id"] for row in snapshot("other_spell_results")}
        for spell_id, reason in OTHER_LEFT.items():
            with self.subTest(spell=spell_id):
                if reason == NOBODY or "no job can learn it" in reason:
                    self.assertEqual(int(self.spells[spell_id]["jobs"], 16), 0)
                    self.assertNotRegex(lists, rf"(?m)^INSERT INTO `mob_spell_lists` VALUES \('[^']*',\d+,{spell_id},")
                self.assertEqual(spell_id in captured, reason != NOBODY)

    def test_scripts_give_the_retail_effect_for_the_retail_time(self):
        """
        The effect retail names (message 230 or 266) is what the script gives; it lasts as long as
        the recording character's own casts (no song duration gear: Wind Carol II 119.3 to 119.7 s;
        Endark II 178.7 s); a Carol II carries its spell's element, as Carol I does.
        """
        ids = status_ids()
        paths = [f"scripts/actions/spells/{OTHER_SCRIPTED[i]}/{self.spells[i]['name']}.lua" for i in sorted(OTHER_SCRIPTED)]
        facts = run_spells(paths)
        carol_element = {446: "FIRE", 447: "ICE", 448: "WIND", 449: "EARTH", 450: "THUNDER", 451: "WATER",
                         452: "LIGHT", 453: "DARK"}
        for spell_id in sorted(OTHER_SCRIPTED):
            name = self.spells[spell_id]["name"]
            with self.subTest(spell=spell_id, name=name):
                self.assertIn(name, facts)
                f = facts[name]
                given = f.get("song", []) + f.get("status", [])
                self.assertEqual(len(given), 1)
                effect, _, duration = given[0][:3]
                self.assertEqual({ids[effect]}, self.named[spell_id])
                if spell_id in carol_element:
                    self.assertEqual(given[0][3:], [carol_element[spell_id], "2"])
                row = self.durations.get(spell_id)
                if row and spell_id not in (446, 452, 453):  # those own casts wore duration gear (164 s to 901 s)
                    low, _, high = (v / 1000 for v in row["duration_ms"])
                    self.assertGreaterEqual(float(duration), low - SLACK, row["lens_url"])
                    self.assertLessEqual(float(duration), high + SLACK, row["lens_url"])


class CarolStacking(unittest.TestCase):
    """
    Review question: does Carol II replace the Carol I of its element, or do both stay? Retail
    keeps both: snapshots/carol_overlap holds the pairs where one landed while the other of the
    same element was on the recording character, and in most the second got its own icon while
    the first stayed on (Wind Carol II https://lens.sruon.dev/c/I3t9_S0BzCPA#packet=15940 beside
    Wind Carol, which stayed 154 s longer). LSB's ApplyBardEffect replaces a song only by one of
    the same status and tier (bardsong::isSameSong, src/map/bard_song_rules.h), so Carol II (tier
    2) beside Carol I (tier 1) keeps both, as retail.
    """

    def test_retail_keeps_carol_i_and_ii_of_one_element(self):
        both = [
            row for row in snapshot("carol_overlap")
            if not row["second_renewed"]
            and (row["first_ended_ms"] is None or row["first_ended_ms"] > row["second_ms"] + 60000)
        ]
        self.assertGreaterEqual(len(both), 5)
        self.assertTrue(any(row["first_spell"] < 446 for row in both))
        self.assertTrue(any(row["first_spell"] >= 446 for row in both))

    def test_lsb_keeps_both(self):
        # songs-1217 moved the rule to bard_song_rules.h, which ApplyBardEffect follows; its C++
        # test (src/test/tests/bard_song_rules_tests.cpp) runs it.
        source = (REPO / "src/map/bard_song_rules.h").read_text()
        self.assertIn("if (existing.statusId != incoming.statusId || existing.tier != incoming.tier)", source)
        self.assertIn("bardsong::plan(", (REPO / "src/map/status_effect_container.cpp").read_text())
        table = (REPO / "scripts/globals/spells/enhancing_song.lua").read_text()
        rows = dict(re.findall(r"(?m)^    \[xi\.magic\.spell\.(\w+?)\s*\] = \{ (\d), xi\.effect\.CAROL,", table))
        for element in ("FIRE", "ICE", "WIND", "EARTH", "LIGHTNING", "WATER", "LIGHT", "DARK"):
            with self.subTest(element=element):
                self.assertEqual((rows[f"{element}_CAROL"], rows[f"{element}_CAROL_II"]), ("1", "2"))


if __name__ == "__main__":
    unittest.main()

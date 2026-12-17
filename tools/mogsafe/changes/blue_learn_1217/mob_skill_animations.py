"""
Writes retail's animation into the rows the server sends for a TP move, taking it only from
captures of the kind of user the row serves in this tree.

Who sends what (category 11 TP moves):
- a monster or a trust sends sql/mob_skills.sql mob_anim_id; so does a player's pet that a script
  makes use a mob skill (useMobAbility: the automaton attachments), or that uses its frame's skill
  list (the automaton);
- a player's avatar or jug pet sends sql/pet_skills.sql pet_anim_id of the pet_skills row whose
  mob_skill_id is the move (src/map/entities/pet_entity.cpp). The 'Pet-<avatar>' skill lists of
  their pools are read only to list a jug pet's Ready moves (src/map/utils/charutils.cpp), so no
  avatar or jug pet sends a mob_skills row.

snapshots/animations_by_kind.json gives every captured move's animations by kind of user: enemy
(the zone's own monsters and their pets, actor_is_mob) or not (trusts and players' pets).

served_by() finds, for each mob_skills row, the kinds that can send it here: 'enemy', 'trust',
'player_pet' (sends the row), and 'pet_list' (an avatar or jug pet list: does not send it). It
reads the skill lists of zone templates and pools, and the moves scripts name.

- A row an enemy sends takes the one animation every enemy capture sends.
- A row trusts or players' pets send, and no enemy, takes the one animation the non-enemy
  captures send, unless a pet_skills row points at the move (those captures could be its pet).
- A row no list or script names takes the one animation all its captures send, leaving out
  non-enemy captures of a move a pet_skills row points at.
- A row only avatar or jug pet lists hold stays as it is: nothing sends it.
- A pet_skills row takes the one animation the non-enemy captures of its move send.

    python3 -I tools/mogsafe/changes/blue_learn_1217/mob_skill_animations.py
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

# Scripts a trust or a player's pet runs: a move they name serves that kind, not an enemy.
TRUST_SCRIPTS = ("scripts/actions/spells/trust/",)
PET_SCRIPTS = ("scripts/globals/pets/", "scripts/actions/abilities/pets/")
# pet_list pets whose skill list the server uses for mob skills: the automaton frames
# (automaton_controller.cpp, automaton_entity.cpp).
AUTOMATON_PETS = ("HarlequinFrame", "ValoredgeFrame", "SharpshotFrame", "StormwakerFrame")
NOT_USERS = ("scripts/enum/", "scripts/commands/", "scripts/specs/")
# Trust pools are spell_list.spellid + 5000 for the trust spells, 896 and up (trustutils.cpp).
TRUST_POOL_FIRST = 896 + 5000


def captured_animations():
    """{(skill id, enemy): {animation: (count, lens_url)}}"""
    data = json.loads((HERE / "snapshots/animations_by_kind.json").read_text())
    out = {}
    for values in data["rows"]:
        row = dict(zip(data["columns"], values))
        out.setdefault((row["skill_id"], bool(row["enemy"])), {})[row["anim"]] = (row["n"], row["lens_url"])
    return out


def template_lists_and_pools():
    """Skill lists the zone templates name, and the pools of templates that name none."""
    lists, pools = set(), set()
    for path in sorted((REPO / "data/zones").glob("*/mobs.yaml")):
        in_templates = False
        pool = skill_list = None
        for line in path.read_text().splitlines() + ["end:"]:
            if re.match(r"^\S", line) or re.match(r"^  \S", line):
                if pool is not None:
                    if skill_list:
                        lists.add(skill_list)
                    else:
                        pools.add(pool)
                pool = skill_list = None
                if re.match(r"^\S", line):
                    in_templates = line.startswith("templates:")
                elif in_templates:
                    pool = 0
                continue
            if pool is None:
                continue
            match = re.match(r"^    (id|skill_list_id):\s*(\d+)", line)
            if match and match[1] == "id":
                pool = int(match[2])
            elif match:
                skill_list = int(match[2])
    return lists, pools


def script_moves():
    """{move id: {'enemy', 'trust', 'player_pet'}} for the moves scripts name by enum or by number."""
    enum = {}
    for match in re.finditer(r"^\s+([A-Z0-9_]+)\s*=\s*(\d+)", (REPO / "scripts/enum/mob_skill.lua").read_text(), re.M):
        enum[match[1]] = int(match[2])
    out = {}
    for path in sorted((REPO / "scripts").rglob("*.lua")):
        rel = path.relative_to(REPO).as_posix()
        if rel.startswith(NOT_USERS):
            continue
        kind = "trust" if rel.startswith(TRUST_SCRIPTS) else "player_pet" if rel.startswith(PET_SCRIPTS) else "enemy"
        text = path.read_text(errors="replace")
        named = {enum[n] for n in re.findall(r"xi\.mobSkill\.([A-Z0-9_]+)", text) if n in enum}
        named |= {int(n) for n in re.findall(r"useMobAbility\(\s*(\d+)", text)}
        for move in named:
            out.setdefault(move, set()).add(kind)
    return out


def served_by():
    """{mob_skills id: set of 'enemy', 'trust', 'player_pet', 'pet_list'}: who holds the row here."""
    pets = {}
    for row in SqlFile.from_file(REPO / "sql/pet_list.sql").rows("pet_list"):
        pets[row["poolid"]] = "player_pet" if row["name"] in AUTOMATON_PETS else "pet_list"
    template_lists, template_pools = template_lists_and_pools()
    list_kinds = {}
    for row in SqlFile.from_file(REPO / "sql/mob_pools.sql").rows("mob_pools"):
        if not row["skill_list_id"]:
            continue
        if row["poolid"] in pets:
            kind = pets[row["poolid"]]
        elif row["poolid"] >= TRUST_POOL_FIRST and row["poolid"] not in template_pools:
            kind = "trust"
        else:
            kind = "enemy"
        list_kinds.setdefault(row["skill_list_id"], set()).add(kind)
    for list_id in template_lists:
        list_kinds.setdefault(list_id, set()).add("enemy")
    out = {}
    for row in SqlFile.from_file(REPO / "sql/mob_skill_lists.sql").rows("mob_skill_lists"):
        out.setdefault(row["mob_skill_id"], set()).update(list_kinds.get(row["skill_list_id"], set()))
    for move, kinds in script_moves().items():
        out.setdefault(move, set()).update(kinds)
    return out


def pet_skill_rows(pet_skills):
    """{move id: [pet_skills rows that send it]}"""
    out = {}
    for row in pet_skills.rows("pet_skills"):
        if row["mob_skill_id"]:
            out.setdefault(row["mob_skill_id"], []).append(row)
    return out


def retail_animation(captures, move, enemy):
    """The one animation retail sends for the move by that kind of user, or None."""
    values = captures.get((move, enemy), {})
    return next(iter(values)) if len(values) == 1 else None


def plan(captures, served, pet_moves):
    """({mob_skills id: animation}, {pet_skill_id: animation}) the captures settle."""
    mob, pet = {}, {}
    for move in sorted({move for move, _ in captures}):
        kinds = served.get(move, set())
        enemy = retail_animation(captures, move, True)
        others = None if move in pet_moves else retail_animation(captures, move, False)
        if "enemy" in kinds:
            value = enemy
        elif kinds & {"trust", "player_pet"}:
            value = others
        elif not kinds:
            found = {v for v in (enemy, others) if v is not None}
            mixed = (move, True) in captures and enemy is None or (move, False) in captures and others is None
            value = found.pop() if len(found) == 1 and not mixed and (move not in pet_moves or enemy) else None
        else:
            value = None
        if value is not None:
            mob[move] = value
        for row in pet_moves.get(move, []):
            value = retail_animation(captures, move, False)
            if value is not None:
                pet[row["pet_skill_id"]] = value
    return mob, pet


def main():
    skills = SqlFile.from_file(REPO / "sql/mob_skills.sql")
    pet_skills = SqlFile.from_file(REPO / "sql/pet_skills.sql")
    mob, pet = plan(captured_animations(), served_by(), pet_skill_rows(pet_skills))
    changed = 0
    for move, value in mob.items():
        row = skills.find(("mob_skills"), mob_skill_id=move)
        if row and row[0]["mob_anim_id"] != value:
            skills.set(row[0], "mob_anim_id", value)
            changed += 1
    for pet_skill, value in pet.items():
        row = pet_skills.find_one("pet_skills", pet_skill_id=pet_skill)
        if row["pet_anim_id"] != value:
            pet_skills.set(row, "pet_anim_id", value)
            changed += 1
    skills.save()
    pet_skills.save()
    print(f"{changed} rows")


if __name__ == "__main__":
    main()

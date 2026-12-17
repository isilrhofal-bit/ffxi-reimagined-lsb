#!/usr/bin/env python3
"""
TP moves retail mobs used that LSB's skill lists lack (gaps check tp_move, kind
retail_tp_move), written into sql/mob_skill_lists.sql and the templates' skill_list_id.

    python3 -I tools/mogsafe/changes/mob_data/tp_moves/gen.py [--refresh]

Reads only the snapshots in this directory and the tree. Deterministic and idempotent: a
second run, or a run on a tree where other kinds' edits are applied, changes nothing more.

Thresholds and rules
--------------------
A subject is an LSB template in one zone (the gaps table's subject). Counts are kept
fights from subject_fights and subject_moves, matched to LSB spawns as gap_tp_move does.

1. Strong evidence that a subject uses move M: M used in >= 3 kept fights, from >= 2
   captures, or in >= 5 fights when they all come from one capture.
2. M must be a move this tree can run: a row in sql/mob_skills.sql whose name matches the
   retail name for that id (letters and digits, case ignored), a script in
   scripts/actions/mobskills/, not commented out of the subject's list, and not a job
   two-hour ability (LSB gives those through the job, not the list).
3. Left unchanged: rows whose subject points at a fork list made by hand (outside this
   generator's region) that already has the move; rows whose subject is an exception in common.py (instance, dynamis,
   era, battlefield, which includes the battlefield zones); kinds unknown (Lua LSB's loader cannot follow, or spawns that
   differ) and moved (the captured id is another LSB mob); notorious monsters whose mob
   script uses or sets skills or phases (useMobAbility, setMobSkillList, MobSkill hooks,
   phase variables); templates missing from the tree.
4. A move goes into the subject's shared skill list L only when no other user of L speaks
   against it. A user speaks against M when it never used M although it used TP moves in
   n >= 20 kept fights and (1 - r)^n < 0.01, where r is the upper end of the 95% Wilson
   interval of M's rate per TP fight pooled over the subjects with strong evidence (the
   upper end, so that doubt splits the list rather than changes other mobs). A user that
   is itself an exception (by zone, template type, or a mob_pools.sql row) also keeps
   L unchanged.
5. Otherwise each subject with strong evidence gets its own list: a copy of L plus its
   moves, under the next free skill_list_id of the fork block 60000 to 60999; subjects
   that end up with the same rows share one list. A subject with no skill list gets a
   list of its strong moves.
6. LSB-only moves: the gaps table has no lsb_tp_move rows at this load (a listed move
   never used in 20 fights or more), so nothing is removed.
"""

import math
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

HERE = Path(__file__).resolve().parent
LISTS_SQL = ROOT / "sql" / "mob_skill_lists.sql"
SKILLS_SQL = ROOT / "sql" / "mob_skills.sql"
POOLS_SQL = ROOT / "sql" / "mob_pools.sql"
MOBSKILL_SCRIPTS = ROOT / "scripts" / "actions" / "mobskills"

MIN_FIGHTS = 3
MIN_CAPTURES = 2
MIN_FIGHTS_ONE_CAPTURE = 5
AGAINST_MIN_TP_FIGHTS = 20
AGAINST_P = 0.01
MARK = "Mogsafe"
# New lists go in the fork's own block (FORK.md, "Reserved ids"), above upstream's lists
# (up to 2114) and its Ambuscade block (30000). The generator owns the rows between
# BLOCK_HEADER and BLOCK_END (common.write_block), and no others.
FORK_FIRST = 60000
FORK_LAST = 60999
BLOCK_HEADER = "-- Lists made from Mogsafe retail captures: fork ids 60000 to 60999, see FORK.md"
BLOCK_END = "-- End of the lists made from Mogsafe retail captures"
# True: a shared list also used by an exception mob (battlefield, instance, Dynamis, era,
# a mob_pools.sql row) is never edited in place; its users with evidence get copies.
# False: such users do not block an in-place edit (they then change too).
COPY_FOR_EXCEPTION_USERS = True

TWO_HOURS = {
    "mighty_strikes", "hundred_fists", "benediction", "manafont", "chainspell",
    "perfect_dodge", "invincible", "blood_weapon", "familiar", "soul_voice",
    "eagle_eye_shot", "meikyo_shisui", "mijin_gakure", "call_wyvern", "astral_flow",
    "azure_lore", "wild_card", "overdrive", "trance", "tabula_rasa", "bolster",
    "elemental_sforzo", "spirit_surge", "brazen_rush", "astral_conduit", "unleash",
}
NM_SCRIPT_SKILLS = re.compile(
    r"useMobAbility|setMobSkillList|SkillList|onMobSkill|onMobWeaponSkill|[Pp]hase"
)


def norm(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def move_of(item):
    match = re.search(r"\((\d+)\)\s*$", item or "")
    return int(match[1]) if match else None


def original_list(lsb_says):
    """The subject's skill list at the gaps table's LSB load, from lsb_says."""
    match = re.match(r"not in skill list (\d+)", lsb_says or "")
    if match:
        return int(match[1])
    if (lsb_says or "").startswith("no skill list"):
        return 0
    return None


def strong(fights, captures):
    return fights >= MIN_FIGHTS and (
        captures >= MIN_CAPTURES or fights >= MIN_FIGHTS_ONE_CAPTURE
    )


def wilson_high(k, n):
    return common.wilson(k, n)[1]


def against(n_tp, rate_high):
    """Whether a user with n_tp TP fights and no use of the move speaks against it."""
    if n_tp < AGAINST_MIN_TP_FIGHTS:
        return False
    if rate_high >= 1:
        return True
    return (1 - rate_high) ** n_tp < AGAINST_P


class Tree:
    """What the plan needs from the tree, read once."""

    def __init__(self):
        self.lists = SqlFile.from_file(LISTS_SQL)
        self.skills = {}
        for row in SqlFile.from_file(SKILLS_SQL).rows("mob_skills"):
            self.skills[row["mob_skill_id"]] = row["mob_skill_name"]
        self.commented = defaultdict(set)
        for line in LISTS_SQL.read_text().splitlines():
            match = re.match(
                r"^--\s*INSERT INTO `mob_skill_lists` VALUES \('[^']*',(\d+),(\d+)\)", line
            )
            if match:
                self.commented[int(match[1])].add(int(match[2]))
        # every user of every list: (folder, template) and ("<pool>", name)
        self.users = defaultdict(set)
        self.templates = {}  # (folder, name) -> {"skill_list": int, "type": str}
        for path in sorted(common.ZONES_DIR.glob("*/mobs.yaml")):
            folder = path.parent.name
            for name, info in scan_templates(path).items():
                self.templates[(folder, name)] = info
                if info["skill_list"]:
                    self.users[info["skill_list"]].add((folder, name))
        # skill list ids Lua names (setMobMod SKILL_LIST, setMobSkillList, list tables):
        # every number on a line of scripts/ that mentions a skill list
        self.lua_lists = set()
        listing = subprocess.run(
            ["git", "-C", str(ROOT), "grep", "-h", "-i", "-E", "skill_?list", "--", "scripts"],
            capture_output=True, text=True,
        ).stdout
        for line in listing.splitlines():
            for number in re.findall(r"\b(\d+)\b", line):
                if 0 < int(number) < 65536:
                    self.lua_lists.add(int(number))
        self.pools = SqlFile.from_file(POOLS_SQL)
        for row in self.pools.rows("mob_pools"):
            if row["skill_list_id"]:
                self.users[row["skill_list_id"]].add(("<pool>", row["name"]))

    def foreign_block_ids(self):
        """Ids of the fork block used outside this generator's region."""
        ours = {id(r) for r in common.block_rows(self.lists, "mob_skill_lists", BLOCK_HEADER, BLOCK_END)}
        return {
            r["skill_list_id"] for r in self.lists.rows("mob_skill_lists")
            if FORK_FIRST <= r["skill_list_id"] <= FORK_LAST and id(r) not in ours
        }

    def list_rows(self, list_id):
        return [r for r in self.lists.rows("mob_skill_lists") if r["skill_list_id"] == list_id]

    def nm_script_uses_skills(self, folder, subject):
        doc = common.mobs_yaml(folder)
        scripts = {subject}
        for spawn in spawns_of(doc, subject):
            value = doc.get(spawn, ["script"])
            if value:
                scripts.add(value.strip("'\""))
        return bool(NM_SCRIPT_SKILLS.search(common.mob_scripts_text(folder, scripts)))


def scan_templates(path):
    """{template: {skill_list, type}} by a read-only scan of the templates section."""
    out = {}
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
            out[current] = {"skill_list": 0, "type": ""}
            continue
        if current is None:
            continue
        match = re.match(r"^    skill_list_id:\s*(\d+)", line)
        if match:
            out[current]["skill_list"] = int(match[1])
        match = re.match(r"^    type:\s*(.*)$", line)
        if match:
            out[current]["type"] = match[1].strip()
    return out


def spawns_of(doc, subject):
    """Spawn ids whose template is the subject (read from the document's text)."""
    spawns = []
    current = None
    in_spawns = False
    for line in doc.lines:
        if re.match(r"^\S", line):
            in_spawns = line.startswith("spawns:")
            continue
        if not in_spawns:
            continue
        match = re.match(r"^  (\d+):\s*$", line)
        if match:
            current = int(match[1])
            continue
        match = re.match(r"^    template:\s*(\S+)", line)
        if match and current is not None and match[1].strip("'\"") == subject:
            spawns.append(current)
    return spawns


def load_evidence(change):
    fights = {}
    for row in change.load("subject_fights").records():
        fights[(row["lsb_zone"], row["subject"])] = row
    moves = {}
    for row in change.load("subject_moves").records():
        moves[(row["lsb_zone"], row["subject"], row["move"])] = row
    names = {row["id"]: row["name"] for row in change.load("move_names").records()}
    return fights, moves, names


def plan(change=None, tree=None):
    """
    The changes the snapshots call for, as a dict:
      add[(list, move)] = [gap rows]           moves added to a shared list
      new[(old list, moves)] = [subjects]      new lists; moves is a sorted tuple
      subjects[(zone, subject)] = {old, moves, gaps}
      unchanged = [(gap_id, category, reason)]
    """
    change = change or Change(HERE)
    tree = tree or Tree()
    fights, moves, names = load_evidence(change)
    gaps = change.load("tp_gaps").records()

    unchanged = []
    candidates = defaultdict(list)  # (zone, subject, list) -> [(move, gap)]
    # Fork lists outside this generator's region are made by hand (for example blu-learn-1217's
    # 60900 to 60905); a subject pointed at one that already has the move is left to it, or a
    # re-run would repoint the subject away from it and renumber every list after its new one.
    hand_lists = tree.foreign_block_ids()
    for gap in gaps:
        gap_id = gap["gap_id"]
        if gap["kind"] != "retail_tp_move":
            reason = {
                "moved": "the captured id is another LSB mob, or none",
                "unknown": "LSB's Lua sets or uses the moves, or its spawns differ",
            }.get(gap["kind"], gap["kind"])
            unchanged.append((gap_id, gap["kind"], reason))
            continue
        zone, subject = gap["zone_id"], gap["subject"]
        found = common.zone_exception(common.zone_folder(zone)) or common.exception_for(zone, subject)
        if found:
            unchanged.append((gap_id, *found))
            continue
        folder = common.zone_folder(zone)
        if (folder, subject) not in tree.templates:
            unchanged.append((gap_id, "moved", f"no template {subject} in {folder}"))
            continue
        move = move_of(gap["item"])
        old = original_list(gap["lsb_says"])
        current = tree.templates[(folder, subject)]["skill_list"]
        if current in hand_lists and any(r["mob_skill_id"] == move for r in tree.list_rows(current)):
            unchanged.append((gap_id, "hand_list", f"list {current}, made by hand outside this generator's region, has it"))
            continue
        evidence = moves.get((zone, subject, move))
        if evidence is None or not strong(evidence["fights"], evidence["captures"]):
            got = f"{evidence['fights']} fights, {evidence['captures']} captures" if evidence else "no kept fights"
            unchanged.append((gap_id, "weak", f"{got}; needs {MIN_FIGHTS} fights from {MIN_CAPTURES} captures, or {MIN_FIGHTS_ONE_CAPTURE} from one"))
            continue
        lsb_name = tree.skills.get(move)
        retail_name = names.get(move)
        if lsb_name is None:
            unchanged.append((gap_id, "no_move", f"move {move} is not in sql/mob_skills.sql"))
            continue
        if not retail_name:
            unchanged.append((gap_id, "unnamed", f"retail gives move {move} no name to check LSB's {lsb_name} against"))
            continue
        if norm(lsb_name) != norm(retail_name):
            unchanged.append((gap_id, "name_differs", f"LSB's move {move} is {lsb_name}, retail's is {retail_name}"))
            continue
        if not (MOBSKILL_SCRIPTS / f"{lsb_name}.lua").exists():
            unchanged.append((gap_id, "no_script", f"no scripts/actions/mobskills/{lsb_name}.lua"))
            continue
        if lsb_name in TWO_HOURS:
            unchanged.append((gap_id, "two_hour", f"{lsb_name} is a job two-hour ability"))
            continue
        if old is None:
            unchanged.append((gap_id, "unknown", f"cannot read the list from {gap['lsb_says']!r}"))
            continue
        if old and move in tree.commented.get(old, ()):
            unchanged.append((gap_id, "lsb_commented", f"list {old} has move {move} commented out"))
            continue
        if gap["nm"] and tree.nm_script_uses_skills(folder, subject):
            unchanged.append((gap_id, "nm_scripted", "notorious monster whose script uses or sets skills or phases"))
            continue
        candidates[(zone, subject, old)].append((move, gap))

    # supporters per (list, move)
    support = defaultdict(list)
    for (zone, subject, old), items in candidates.items():
        for move, gap in items:
            support[(old, move)].append((zone, subject, gap))

    exception_users = {}
    for list_id, users in tree.users.items():
        blocked = []
        for folder, name in sorted(users):
            if folder == "<pool>":
                blocked.append(f"pool {name}")
                continue
            ty = tree.templates[(folder, name)]["type"]
            if common.zone_exception(folder) or set(re.findall(r"[a-z_]+", ty)) & {"battlefield", "event"}:
                blocked.append(f"{folder}/{name}")
        exception_users[list_id] = blocked

    users_by_list = defaultdict(list)  # original list -> subject_fights rows
    for (zone, subject), row in fights.items():
        if row["skill_list"]:
            users_by_list[row["skill_list"]].append(row)

    add = {}
    extras = defaultdict(set)  # (zone, subject, old) -> moves needing an own list
    subject_gaps = defaultdict(list)
    for (old, move), supporters in sorted(support.items()):
        used = sum(moves[(z, s, move)]["fights"] for z, s, _ in supporters)
        tp = sum(max(fights[(z, s)]["tp_fights"], moves[(z, s, move)]["fights"]) for z, s, _ in supporters)
        rate_high = wilson_high(used, tp)
        reasons = []
        if old == 0:
            reasons.append("no skill list")
        elif not tree.list_rows(old):
            # A template can name a list id no row has: it has no skill list either, and a
            # row added "to" that list would have no row to be written after.
            reasons.append(f"no skill list (list {old} has no rows)")
        else:
            supporter_keys = {(z, s) for z, s, _ in supporters}
            for row in users_by_list.get(old, []):
                key = (row["lsb_zone"], row["subject"])
                if key in supporter_keys or (key[0], key[1], move) in moves:
                    continue
                if against(row["tp_fights"], rate_high):
                    reasons.append(f"{row['subject']} (zone {row['lsb_zone']}) never used it in {row['tp_fights']} TP fights")
            if COPY_FOR_EXCEPTION_USERS and exception_users.get(old):
                reasons.append("list also used by " + ", ".join(exception_users[old][:5]))
            if old in tree.lua_lists:
                reasons.append(f"Lua names list {old}")
        if not reasons:
            add[(old, move)] = [gap for _, _, gap in supporters]
        else:
            for z, s, gap in supporters:
                extras[(z, s, old)].add(move)
                subject_gaps[(z, s, old)].append((gap, reasons[0]))

    new = defaultdict(list)
    for (zone, subject, old), mv in sorted(extras.items()):
        new[(old, tuple(sorted(mv)))].append((zone, subject))

    return {
        "add": add,
        "new": dict(new),
        "subject_gaps": dict(subject_gaps),
        "unchanged": unchanged,
        "fights": fights,
        "moves": moves,
        "tree": tree,
    }


def list_name(tree, list_id):
    rows = tree.list_rows(list_id)
    return rows[0]["skill_list_name"] if rows else None


def apply(result):
    tree = result["tree"]
    sql = tree.lists
    changed = []

    # 1. moves added to shared lists
    for (list_id, move), gaps in sorted(result["add"].items()):
        rows = tree.list_rows(list_id)
        if not any(r["mob_skill_id"] == move for r in rows):
            before = [r for r in rows if r["mob_skill_id"] < move]
            anchor = before[-1] if before else rows[-1]
            sql.insert(
                "mob_skill_lists",
                [rows[0]["skill_list_name"], list_id, move],
                after=anchor,
                comment=f"{tree.skills[move]}, retail ({MARK})",
            )
        changed.append((
            "sql/mob_skill_lists.sql", f"list {list_id}", "add_row", "", move,
            f"{tree.skills[move]}: " + "; ".join(
                f"{g['subject']} {result['moves'][(g['zone_id'], g['subject'], move)]['fights']} fights"
                for g in gaps
            ),
            " ".join(g["gap_id"] for g in gaps),
        ))

    # 2. new lists, written whole into the fork block region (common.write_block), which
    #    replaces what an earlier run wrote, so a re-run gives the same ids
    ordered = sorted(result["new"].items())
    new_ids = common.allocate_ids(len(ordered), FORK_FIRST, FORK_LAST, tree.foreign_block_ids())
    block = []
    for new_id, ((old, mv), subjects) in zip(new_ids, ordered):
        marker = f"copy of list {old} + {','.join(map(str, mv))} for {' '.join(f'{z}/{s}' for z, s in subjects)}"
        base = sorted({r["mob_skill_id"] for r in tree.list_rows(old)} | set(mv)) if old else list(mv)
        name = (list_name(tree, old) if old else None) or subjects[0][1]
        members = []
        for move in base:
            note = f"{tree.skills.get(move, move)}"
            if move in mv:
                note += f", retail ({MARK})"
            members.append(([name[:40], new_id, move], note))
        block.append((f"{new_id}: {marker}", members))
        list_gaps = []
        for zone, subject in subjects:
            folder = common.zone_folder(zone)
            doc = common.mobs_yaml(folder)
            doc.set(subject, ["skill_list_id"], new_id)
            gaps = [g for g, _ in result["subject_gaps"][(zone, subject, old)]]
            why = result["subject_gaps"][(zone, subject, old)][0][1]
            changed.append((
                f"data/zones/{folder}/mobs.yaml", subject, "repoint", old or "none", new_id,
                f"own list {new_id} = list {old} + " + ", ".join(
                    f"{tree.skills[m]} {result['moves'][(zone, subject, m)]['fights']} fights" for m in mv
                ) + f"; shared list kept because {why}",
                " ".join(g["gap_id"] for g in gaps),
            ))
            list_gaps += [g["gap_id"] for g in gaps]
        changed.append((
            "sql/mob_skill_lists.sql", f"list {new_id}", "new_list", f"list {old}", " ".join(map(str, mv)),
            marker, " ".join(list_gaps),
        ))
    common.write_block(sql, "mob_skill_lists", BLOCK_HEADER, BLOCK_END, block)
    sql.save()
    common.save_all()
    return changed


def main(argv):
    change = Change(HERE)
    if "--refresh" in argv:
        print(change.refresh_plan(), end="")
        return 0
    result = plan(change)
    changed = apply(result)
    changed_ids = {gid for c in changed for gid in c[6].split()}
    unchanged = [u for u in result["unchanged"] if u[0] not in changed_ids]
    common.write_csv(
        HERE / "changed.csv",
        ["file", "target", "op", "old", "new", "evidence", "gap_ids"],
        changed,
    )
    common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], sorted(unchanged))
    adds = sum(1 for c in changed if c[2] == "add_row")
    lists = len({c[1] for c in changed if c[2] == "new_list"})
    repoints = sum(1 for c in changed if c[2] == "repoint")
    print(f"rows added to shared lists: {adds}; new lists: {lists}; templates repointed: {repoints}; gap rows unchanged: {len(unchanged)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

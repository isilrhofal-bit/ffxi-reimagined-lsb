#!/usr/bin/env python3
"""
Mob spell lists from retail captures (Mogsafe gaps, check 'spell').

    python3 -I tools/mogsafe/changes/mob_data/spells/gen.py [--refresh]

Reads the snapshots and the tree as it was at BASE (git show), so a re-run on a tree that
already holds these edits, or other kinds' edits, gives the same result. Writes
sql/mob_spell_lists.sql and the spell_list_id of templates in data/zones/*/mobs.yaml, then
changed.csv and unchanged.csv beside this file.

A subject is an LSB template in one zone; its evidence is subject_spells (each spell it
cast or began in kept fights) and subject_fights (its kept fights, and those with a spell).

Adding a spell (gap kinds retail_spell, and retail_spell_level, where the list holds the
spell only at levels the mob never spawns at):
  - the subject finished the spell in >= 3 fights, from >= 2 captures (FINISHED_FIGHTS,
    CAPTURES); fewer is weak and listed;
  - the spell has an id in sql/spell_list.sql;
  - a spell that costs MP (mpCost > 0, not a song, ninjutsu or trust spell; geomancy
    costs MP) is added only for a mob LSB gives MP: an MP job (MP_JOBS, as mobutils.cpp's
    hasMp switches; GEO and RUN get none) or the mp_base mob mod (its template's or its
    species'), or the no_spell_cost mob mod. LSB refuses the cast otherwise
    (CMagicState::HasCost), so a job change would be needed, which is not this kind.
  Level range of a new row: from the lowest level the subject spawns at in LSB (or the
  lowest retail level when its spawns set none), whichever is lower, to 255. A widened row
  keeps its own bounds and is stretched to cover the subject's spawn levels and the retail
  levels it was seen casting at.

Removing a spell (gap kind lsb_spell: listed at levels the mob spawns at, never cast):
  - >= 50 kept fights in which the subject cast or began other spells (REMOVE_FIGHTS);
  - not a conditional spell (CONDITIONAL: raise, reraise, arise, tractor, escape, warp,
    retrace, teleport, recall, the -na spells, erase, esuna, sacrifice, sneak, invisible,
    deodorize), whose use depends on the fight rather than the mob;
  - not an NM whose script exists (scripted phases), and not a subject whose script
    changes its spell list or casts by itself (setSpellList, castSpell, spellList).

Shared lists: a list is changed in place only when every user of it is an LSB template
that is not an exception (common.py), the list is not one of the DEFAULT lists (1, 2) and
no Lua script names it. Then:
  - a spell is added (or a row widened) in place when no well-observed user, one with
    >= 20 fights with spells (WELL_OBSERVED), never cast or began that spell;
  - a spell is removed in place when every user with any fight with spells qualifies
    for the removal on its own.
Otherwise the subjects with evidence get a new list: a copy of their list's rows (after
the in-place edits) with their own additions and removals, the same level ranges. Subjects
whose new lists come out identical share one. Templates without a list get a new list of
their additions.
"""

import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.common import MogsafeError  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

ROOT = common.ROOT
BASE = "1d0404aad2"  # the tree before the mob data changes; Mogsafe compared upstream 8f07f3219e
LISTS_SQL = "sql/mob_spell_lists.sql"
TABLE = "mob_spell_lists"

FINISHED_FIGHTS = 3
CAPTURES = 2
WELL_OBSERVED = 20
REMOVE_FIGHTS = 50
DEFAULT_LISTS = {1, 2}
# New lists go in the fork's own block (FORK.md, "Reserved ids"), which upstream does not
# use: LoadMobSpellList reads only ids below MAX_MOBSPELLLIST_ID (5000). The generator owns
# the rows between BLOCK_HEADER and BLOCK_END (common.write_block), and no others.
FORK_FIRST = 4000
FORK_LAST = 4999
BLOCK_HEADER = "-- Lists made from Mogsafe retail captures: fork ids 4000 to 4999, see FORK.md"
BLOCK_END = "-- End of the lists made from Mogsafe retail captures"

CONDITIONAL = re.compile(
    r"^(raise|reraise|arise|tractor|escape|warp|retrace|teleport|recall|poisona|paralyna|"
    r"blindna|silena|stona|viruna|cursna|erase|esuna|sacrifice|sneak|invisible|deodorize)"
)
# A mob has MP only when mobutils.cpp gives it some: a main or sub job in its hasMp
# switches (PLD WHM BLM RDM DRK BLU SCH SMN; not GEO or RUN), or the mp_base mob mod.
# stats.mp sets the amount only for such a mob. The no_spell_cost mob mod lets it cast
# without MP (battleutils CanAffordSpell).
MP_JOBS = {"pld", "whm", "blm", "rdm", "drk", "blu", "sch", "smn"}
# A spell costs MP unless its group is song, ninjutsu or trust (CSpell::hasMPCost) or its
# mpCost is 0; geomancy costs MP.
NO_MP_GROUPS = {1, 4, 8}
SCRIPT_SPELLS = re.compile(r"setSpellList|castSpell|spellList|SpellList")


def costs_mp(row):
    """Whether LSB needs MP to cast the spell_list.sql row (CSpell::hasMPCost, mpCost)."""
    return (row["mpCost"] or 0) > 0 and int(row["group"]) not in NO_MP_GROUPS


def git_show(path):
    return subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{BASE}:{path}"],
        check=True, capture_output=True, text=True,
    ).stdout


# -- the tree at BASE ---------------------------------------------------------------


def parse_templates(text):
    """({template: {'spawn_levels': [], 'scripts': set()}}, [spawn dicts]) of a mobs.yaml."""
    out = {}
    spawns = []
    section = None
    current = None
    spawn = None
    for line in text.splitlines():
        if re.match(r"^\S", line):
            section = line.rstrip(":").strip()
            current = spawn = None
            continue
        match = re.match(r"^  ([^\s#][^:]*):\s*$", line)
        if match:
            name = match[1].strip("'\"")
            if section == "templates":
                current = out.setdefault(name, {"spawn_levels": [], "scripts": set()})
            elif section == "spawns":
                spawn = {"template": None, "script": None, "level": None}
                spawns.append(spawn)
            continue
        if section == "spawns" and spawn is not None:
            kv = re.match(r"^    (template|script|level):\s*(.+?)\s*$", line)
            if kv:
                spawn[kv[1]] = kv[2]
    return out, spawns


def load_base():
    """Templates per zone, list rows, spell info and Lua list references at BASE."""
    folders = common.zone_folders()
    ids = {folder: zid for zid, folder in folders.items()}
    templates = {}  # (zone_id, name): info
    for folder in sorted(ids):
        path = f"data/zones/{folder}/mobs.yaml"
        if not (ROOT / path).exists():
            continue
        text = git_show(path)
        doc = MobsYaml(text, path)
        names, spawns = parse_templates(text)
        for spawn in spawns:
            name = (spawn["template"] or "").strip("'\"")
            if name in names:
                if spawn["level"]:
                    nums = [int(n) for n in re.findall(r"\d+", spawn["level"])]
                    if len(nums) == 2 and nums[1] > 0:
                        names[name]["spawn_levels"].append((nums[0], nums[1]))
                names[name]["scripts"].add((spawn["script"] or name).strip("'\""))
        for name, info in names.items():
            def get(path_):
                try:
                    return doc.get(name, path_, section="templates")
                except MogsafeError:
                    return None
            sl = get(["spell_list_id"])
            info.update(
                zone_id=ids[folder], folder=folder, file=path,
                spell_list=int(sl) if sl else 0,
                own_spells=get(["spells"]) is not None or _has_block(doc, name, "spells"),
                types=set(re.findall(r"[a-z_]+", get(["type"]) or "")),
                jobs=set(re.findall(r"[a-z]+", get(["attributes", "jobs"]) or "")),
                mp_base=get(["attributes", "mob_mods", "mp_base"])
                or common.species_mob_mods((get(["species"]) or "").strip("'\"")).get("mp_base"),
                no_spell_cost=get(["attributes", "mob_mods", "no_spell_cost"])
                or common.species_mob_mods((get(["species"]) or "").strip("'\"")).get("no_spell_cost"),
            )
            templates[(ids[folder], name)] = info

    lists = defaultdict(dict)  # id: {spell: (min, max)}
    list_names = {}
    for row in SqlFile.from_text(git_show(LISTS_SQL), LISTS_SQL).rows(TABLE):
        lists[row["spell_list_id"]][row["spell_id"]] = (row["min_level"], row["max_level"])
        list_names.setdefault(row["spell_list_id"], row["spell_list_name"])

    spells = {}
    for row in SqlFile.from_text(git_show("sql/spell_list.sql")).rows("spell_list"):
        spells[row["spellid"]] = (row["name"], costs_mp(row))

    pool_lists = defaultdict(list)
    for row in SqlFile.from_text(git_show("sql/mob_pools.sql")).rows("mob_pools"):
        if row["spellList"]:
            pool_lists[row["spellList"]].append(row["name"])

    lua_lists = set()
    listing = subprocess.run(
        ["git", "-C", str(ROOT), "grep", "-h", "-i", "-E", "spell_?list", BASE, "--", "scripts"],
        capture_output=True, text=True,
    ).stdout
    for line in listing.splitlines():
        for number in re.findall(r"\b(\d+)\b", line.split(":", 2)[-1]):
            if 0 < int(number) < 10000:
                lua_lists.add(int(number))
    return templates, lists, list_names, spells, pool_lists, lua_lists


def _has_block(doc, name, key):
    try:
        line = doc._mob_line(name, "templates")
    except MogsafeError:
        return False
    return key in doc._children(line)[0]


def script_text(folder, script):
    """The text of the mob script (common.mob_script), or None when it does not exist."""
    path = common.mob_script(folder, script)
    return path.read_text(errors="replace") if path else None


# -- evidence ----------------------------------------------------------------------


def load_evidence():
    change = Change(HERE)
    gaps = change.load("spell_gaps").records()
    ss = defaultdict(dict)
    for row in change.load("subject_spells").records():
        ss[(row["zone_id"], row["subject"])][row["spell"]] = row
    sf = {}
    for row in change.load("subject_fights").records():
        sf[(row["lsb_zone"], row["subject"])] = row
    return gaps, ss, sf


def spell_id(item):
    match = re.search(r"\((\d+)\)\s*$", item or "")
    return int(match[1]) if match else None


# -- the plan ----------------------------------------------------------------------


def plan():
    """
    (list_rows, template_lists, changed, unchanged): list_rows {list id: {spell: (min,
    max)}} for every list to write in full, template_lists {(zone, template): list id},
    and the rows of changed.csv and unchanged.csv.
    """
    templates, lists, list_names, spells, pool_lists, lua_lists = load_base()
    gaps, ss, sf = load_evidence()
    unchanged = []
    requests = defaultdict(lambda: {"add": {}, "remove": set(), "gaps": defaultdict(list)})

    def casting_fights(key):
        row = sf.get(key)
        return row["casting_fights"] if row else 0

    for gap in gaps:
        kind, zone, subject = gap["kind"], gap["zone_id"], gap["subject"]
        gid = gap["gap_id"]
        key = (zone, subject)
        if kind not in ("retail_spell", "retail_spell_level", "lsb_spell"):
            unchanged.append((gid, kind, "Mogsafe could not compare it (moved or unknown)"))
            continue
        found = common.exception_for(zone, subject)
        if found:
            unchanged.append((gid, found[0], found[1]))
            continue
        info = templates.get(key)
        if info is None:
            unchanged.append((gid, "moved", "no such template at BASE"))
            continue
        if info["own_spells"]:
            unchanged.append((gid, "own_spells", "template lists its spells itself (spells:)"))
            continue
        sid = spell_id(gap["item"])
        if sid not in spells:
            unchanged.append((gid, "unknown_spell", f"spell {sid} not in sql/spell_list.sql"))
            continue
        name = spells[sid][0]
        if kind == "lsb_spell":
            if CONDITIONAL.match(name):
                unchanged.append((gid, "conditional", f"{name}: its use depends on the fight"))
                continue
            texts = [script_text(info["folder"], s) for s in info["scripts"]]
            texts = [t for t in texts if t]
            if "notorious" in info["types"] and texts:
                unchanged.append((gid, "nm_script", "NM with a script: phases may change its casting"))
                continue
            if any(SCRIPT_SPELLS.search(t) for t in texts):
                unchanged.append((gid, "script", "its script sets spell lists or casts"))
                continue
            if gap["fights"] < REMOVE_FIGHTS:
                unchanged.append((gid, "weak", f"never cast in {gap['fights']} fights with spells; needs {REMOVE_FIGHTS}"))
                continue
            if sid in ss[key]:
                unchanged.append((gid, "weak", "subject_spells shows it cast or began"))
                continue
            requests[key]["remove"].add(sid)
            requests[key]["gaps"][("remove", sid)].append(gid)
            continue
        ev = ss[key].get(sid)
        if ev is None or ev["finished_fights"] < FINISHED_FIGHTS or ev["captures"] < CAPTURES:
            got = f"{ev['finished_fights']} fights, {ev['captures']} captures" if ev else "no finished cast"
            unchanged.append((gid, "weak", f"{got}; needs {FINISHED_FIGHTS} fights from {CAPTURES} captures"))
            continue
        lows = [lo for lo, _ in info["spawn_levels"]] + ([ev["lo"]] if ev["lo"] else [])
        highs = [hi for _, hi in info["spawn_levels"]] + ([ev["hi"]] if ev["hi"] else [])
        lo, hi = (min(lows) if lows else 1), (max(highs) if highs else 255)
        requests[key]["add"][sid] = (lo, hi)
        requests[key]["gaps"][("add", sid)].append(gid)

    # MP: a spell that costs MP is added only for a mob LSB gives MP (or no spell cost);
    # otherwise LSB refuses the cast (CMagicState::HasCost), and a job change is needed
    for key, req in list(requests.items()):
        info = templates[key]
        has_mp = bool(info["jobs"] & MP_JOBS) or info["mp_base"] or info["no_spell_cost"]
        if has_mp:
            continue
        for sid in [s for s in req["add"] if spells[s][1]]:
            for gid in req["gaps"][("add", sid)]:
                jobs = "/".join(sorted(info["jobs"])) or "none set"
                unchanged.append((gid, "no_mp", f"{spells[sid][0]} costs MP and LSB gives the mob none (jobs {jobs}): needs a job change"))
            del req["add"][sid]

    users = defaultdict(list)
    for key, info in templates.items():
        if info["spell_list"]:
            users[info["spell_list"]].append(key)

    def user_ok(key):
        info = templates[key]
        return not (common.exception_for(*key) or info["own_spells"])

    final_lists = {}
    template_lists = {}
    changed = []
    leftovers = defaultdict(lambda: {"add": {}, "remove": set()})

    for list_id in sorted({templates[k]["spell_list"] for k in requests if templates[k]["spell_list"]}):
        rows = dict(lists[list_id])
        list_users = users[list_id]
        in_place = (
            list_id not in DEFAULT_LISTS
            and list_id not in lua_lists
            and not pool_lists.get(list_id)
            and all(user_ok(u) for u in list_users)
        )
        asking = [u for u in list_users if u in requests]
        spells_asked = sorted({s for u in asking for s in requests[u]["add"]})
        for sid in spells_asked:
            askers = [u for u in asking if sid in requests[u]["add"]]
            contra = [
                u for u in list_users
                if u not in askers and casting_fights(u) >= WELL_OBSERVED and sid not in ss[u]
            ]
            if in_place and not contra:
                lo = min(requests[u]["add"][sid][0] for u in askers)
                hi = max(requests[u]["add"][sid][1] for u in askers)
                rows[sid] = _merged(rows.get(sid), lo, hi)
                gids = [g for u in askers for g in requests[u]["gaps"][("add", sid)]]
                changed.append(_row_change(list_id, sid, lists[list_id].get(sid), rows[sid], spells, gids,
                                           f"in place; {len(list_users)} users, none of the well observed contradicts"))
            else:
                for u in askers:
                    leftovers[u]["add"][sid] = requests[u]["add"][sid]
        removals = sorted({s for u in asking for s in requests[u]["remove"]})
        for sid in removals:
            askers = [u for u in asking if sid in requests[u]["remove"]]
            with_data = [u for u in list_users if casting_fights(u) > 0]
            if in_place and set(with_data) <= set(askers):
                gids = [g for u in askers for g in requests[u]["gaps"][("remove", sid)]]
                changed.append(_row_change(list_id, sid, rows.get(sid), None, spells, gids,
                                           f"in place; every user with spells seen ({len(with_data)}) never cast it"))
                rows.pop(sid, None)
            else:
                for u in askers:
                    leftovers[u]["remove"].add(sid)
        if rows != lists[list_id]:
            final_lists[list_id] = rows

    # New lists for the subjects whose edits could not go in place. The subjects on one base
    # list share its variant: each takes every addition another of them showed, unless it
    # is well observed and never cast that spell itself; removals stay each subject's own.
    groups = defaultdict(list)
    by_base = defaultdict(list)
    for key in sorted(leftovers):
        by_base[templates[key]["spell_list"]].append(key)
    for base_id, keys in sorted(by_base.items()):
        ranges = {}
        for key in keys:
            for sid, (lo, hi) in leftovers[key]["add"].items():
                old = ranges.get(sid)
                ranges[sid] = (lo, hi) if old is None else (min(old[0], lo), max(old[1], hi))
        for key in keys:
            rows = dict(final_lists.get(base_id, lists[base_id]))
            for sid, (lo, hi) in sorted(ranges.items()):
                own = sid in leftovers[key]["add"]
                if own or casting_fights(key) < WELL_OBSERVED or sid in ss[key]:
                    rows[sid] = _merged(rows.get(sid), lo, hi)
            for sid in leftovers[key]["remove"]:
                rows.pop(sid, None)
            groups[(base_id, tuple(sorted(rows.items())))].append(key)
    nolist = [k for k, r in sorted(requests.items()) if not templates[k]["spell_list"] and r["add"]]
    for key in nolist:
        rows = {sid: (lo, 255) for sid, (lo, hi) in requests[key]["add"].items()}
        groups[(0, tuple(sorted(rows.items())))].append(key)

    ordered = sorted(groups.items(), key=lambda g: (g[0][0], sorted(g[1])))
    new_ids = common.allocate_ids(len(ordered), FORK_FIRST, FORK_LAST, foreign_block_ids())
    new_names = {}
    for new_id, ((base_id, rows), keys) in zip(new_ids, ordered):
        final_lists[new_id] = dict(rows)
        first = sorted(keys)[0][1]
        new_names[new_id] = ("Retail_" + first)[:30]
        for key in keys:
            template_lists[key] = new_id
            req = requests[key]
            info = templates[key]
            base_rows = lists[base_id] if base_id else {}
            notes = []
            for sid in sorted(set(base_rows) | set(dict(rows))):
                old, new = base_rows.get(sid), dict(rows).get(sid)
                if old != new:
                    notes.append(f"{spells[sid][0]} {_fmt(old)}->{_fmt(new)}")
            gids = [g for k2, v in req["gaps"].items() for g in v
                    if (k2[0] == "add" and k2[1] in dict(rows)) or (k2[0] == "remove" and k2[1] not in dict(rows))]
            changed.append((info["file"], f"template {key[1]}", "spell_list_id",
                            base_id or "none", new_id,
                            f"new list {new_id} = list {base_id or 'none'} with " + "; ".join(notes) + f" [{' '.join(gids)}]"))
    for list_id, rows in sorted(final_lists.items()):
        if FORK_FIRST <= list_id <= FORK_LAST:
            for sid, rng in sorted(rows.items()):
                changed.append((LISTS_SQL, f"list {list_id}", "new_list_row", "", f"{sid} {spells[sid][0]} {_fmt(rng)}", new_names[list_id]))

    # rows of gaps asked for but not done (leftover for a subject without a new list cannot happen)
    done_gids = set()
    for row in changed:
        done_gids.update(re.findall(r"spell/[^\s\]]+", row[-1]))
    for key, req in requests.items():
        for (op, sid), gids in req["gaps"].items():
            for gid in gids:
                if gid not in done_gids and not any(g == gid for g, _, _ in unchanged):
                    unchanged.append((gid, "not_applied", f"{op} {sid} dropped"))
    names = dict(list_names)
    names.update(new_names)
    return final_lists, names, template_lists, changed, unchanged, spells, lists


def _merged(old, lo, hi):
    if old is None:
        return (lo, 255)
    return (min(old[0], lo), max(old[1], hi))


def _fmt(rng):
    return "none" if rng is None else f"{rng[0]}~{rng[1]}"


def _row_change(list_id, sid, old, new, spells, gids, why):
    op = "add_row" if old is None else ("remove_row" if new is None else "widen_row")
    return (LISTS_SQL, f"list {list_id}", op, f"{sid} {spells[sid][0]} {_fmt(old)}",
            f"{sid} {spells[sid][0]} {_fmt(new)}", f"{why} [{' '.join(gids)}]")


# -- writing -----------------------------------------------------------------------


def _spacing_like(new, anchor):
    """Give a new row the gap before its comment that the row it follows has."""
    gap = re.match(r"\);(\s*)--", anchor.parts[-1])
    if gap:
        new.parts[-1] = re.sub(r"^\);\s*--", ");" + gap[1] + "--", new.parts[-1])


def foreign_block_ids(sql=None):
    """Ids in the fork block that the tree uses outside this generator's region."""
    sql = sql or SqlFile.from_file(ROOT / LISTS_SQL)
    ours = {id(r) for r in common.block_rows(sql, TABLE, BLOCK_HEADER, BLOCK_END)}
    return {
        r["spell_list_id"] for r in sql.rows(TABLE)
        if FORK_FIRST <= r["spell_list_id"] <= FORK_LAST and id(r) not in ours
    }


def write_lists(final_lists, names, spells, base_lists, sql=None):
    """
    Write the planned lists. The lists of the fork block are written whole into this
    generator's region (common.write_block), which replaces what an earlier run wrote.
    Any other list gets only the planned edits, the difference between its rows at BASE
    and the plan: rows the tree has beyond BASE are left alone, and no row is deleted
    that the plan did not remove.
    """
    sql = sql or SqlFile.from_file(ROOT / LISTS_SQL)
    block = []
    for list_id, wanted in sorted(final_lists.items()):
        if FORK_FIRST <= list_id <= FORK_LAST:
            block.append((
                f"{names[list_id]} ({list_id})",
                [([names[list_id], list_id, sid, lo, hi], f"{spells[sid][0]} ({lo}~{hi})")
                 for sid, (lo, hi) in sorted(wanted.items())],
            ))
            continue
        base = base_lists.get(list_id, {})
        current = [r for r in sql.rows(TABLE) if r["spell_list_id"] == list_id]
        for row in current:
            if row["spell_id"] in base and row["spell_id"] not in wanted:
                sql.delete(row)
        for sid, (lo, hi) in sorted(wanted.items()):
            if base.get(sid) == (lo, hi):
                continue
            current = [r for r in sql.rows(TABLE) if r["spell_list_id"] == list_id]
            _set_row(sql, list_id, sid, lo, hi, names, spells, current)
    common.write_block(sql, TABLE, BLOCK_HEADER, BLOCK_END, block)
    return sql


def _set_row(sql, list_id, sid, lo, hi, names, spells, current):
    """Make the row (list_id, sid) of an existing list hold lo~hi: update it, or insert it
    in spell order."""
    comment = f"{spells[sid][0]} ({lo}~{hi})"
    row = next((r for r in current if r["spell_id"] == sid), None)
    if row is not None:
        if (row["min_level"], row["max_level"]) != (lo, hi):
            sql.set(row, "min_level", lo)
            sql.set(row, "max_level", hi)
            row.parts[-1] = re.sub(r"\(\d+ ?~ ?\d+\)", f"({lo}~{hi})", row.parts[-1], count=1)
        return
    if not current:
        raise MogsafeError(f"list {list_id} has no rows in {LISTS_SQL} to add {sid} beside")
    after = max((r for r in current if r["spell_id"] < sid), key=lambda r: r["spell_id"], default=None)
    if after is None:
        new = sql.insert(TABLE, [names[list_id], list_id, sid, lo, hi], after=current[0], comment=comment)
        _spacing_like(new, current[0])
        sql.items.remove(new)
        sql.items.insert(sql.items.index(current[0]), new)
    else:
        new = sql.insert(TABLE, [names[list_id], list_id, sid, lo, hi], after=after, comment=comment)
        _spacing_like(new, after)


def write_templates(template_lists):
    for (zone, name), list_id in sorted(template_lists.items()):
        doc = common.mobs_yaml(common.zone_folder(zone))
        if doc.get(name, ["spell_list_id"], section="templates") is not None:
            doc.set(name, ["spell_list_id"], list_id, section="templates")
            continue
        line = doc._mob_line(name, "templates")
        children, indent = doc._children(line)
        anchor = children.get("skill_list_id")
        if anchor is None:
            after = max(children.get(k, -1) for k in ("id", "species", "display_name", "type", "roam"))
            anchor = doc._block_last(after) + 1
        doc.lines[anchor:anchor] = [" " * indent + f"spell_list_id: {list_id}"]
        doc._mobs.clear()
        doc._realign([anchor])
    common.save_all()


def main(argv):
    if "--refresh" in argv:
        print(Change(HERE).refresh_plan(), end="")
        return 0
    final_lists, names, template_lists, changed, unchanged, spells, base_lists = plan()
    if "--dry" not in argv:
        write_lists(final_lists, names, spells, base_lists).save()
        write_templates(template_lists)
    common.write_csv(HERE / "changed.csv", ["file", "target", "op", "old", "new", "evidence"], changed)
    common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], sorted(unchanged))
    counts = defaultdict(int)
    for row in changed:
        counts[row[2]] += 1
    cats = defaultdict(int)
    for row in unchanged:
        cats[row[1]] += 1
    print("changed:", dict(counts))
    print("unchanged:", dict(sorted(cats.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

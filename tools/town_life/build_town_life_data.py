#!/usr/bin/env python3
"""Builds the generated data of the town life module (modules/local/lua/town_life.lua).

Run from the repository root:
    python3 -I tools/town_life/build_town_life_data.py [--seed N]

Reads only this repository's files and writes:
  modules/local/lua/town_life/gates.lua  the zone lines of the town areas (data/zones/<zone>/zone.yaml):
                                         where to walk to leave an area, where that leads, where you
                                         arrive. A line back into the same area is a Mog House door.
  modules/local/lua/town_life/looks.lua  looks for the people of the towns:
      outfits[job][bracket]   adventurer gear for this era (levels up to 99, item level gear at 99)
                              from sql/item_equipment.sql, sql/item_weapon.sql, sql/item_basic.sql
      citizens[race]          the gear of the unarmed townspeople of the town areas (npcs.yaml)
      children[race]          { face, gear } of the child NPCs (races 29 to 31) of the town areas

Every gear string is 32 hex digits: head body hands legs feet main sub ranged, each a 16-bit value
with the slot in its top nibble, written low byte first (src/common/utils.cpp stringToLook).

The child races wear only the parts of the child NPCs the client exports (the tools repository's
gear_list.py: the child NPC races wear no items), so a child look here is always a whole look of an
existing child NPC of these areas.

Adapted from XI: Forever Offline by Hurami89 (https://github.com/Hurami89/xi-forever-offline,
commit e98d297e71, crowds/build_crowds_data.py and crowds/build_gates_data.py). GPL-3.0, the same
as this project. Changed: this era's level brackets and jobs, item level gear, every item id range,
looks of the townspeople and children, YAML read with the repository's own files.
"""
import argparse
import math
import os
import random
import re
import sys

import yaml

# The town areas with town life (data/zones/<folder>). Another town follows by adding its folders
# here and its plan to modules/local/lua/town_life/towns.lua.
TOWN_FOLDERS = ["southern_san_doria", "northern_san_doria", "port_san_doria"]

BRACKETS = [10, 20, 30, 40, 50, 60, 70, 80, 90, 99]
OUTFITS_PER = 8
JOBS = ["WAR", "MNK", "WHM", "BLM", "RDM", "THF", "PLD", "DRK", "BST", "BRD", "RNG", "SAM", "NIN", "DRG", "SMN",
        "BLU", "COR", "PUP", "DNC", "SCH", "GEO", "RUN"]
# item_weapon.skill: 1 hand-to-hand 2 dagger 3 sword 4 great sword 5 axe 6 great axe 7 scythe 8 polearm
# 9 katana 10 great katana 11 club 12 staff 25 archery 26 marksmanship
MAIN_SKILLS = {
    "WAR": [6, 5, 4], "MNK": [1], "WHM": [11, 12], "BLM": [12, 11], "RDM": [3, 2], "THF": [2], "PLD": [3, 11],
    "DRK": [7, 4], "BST": [5], "BRD": [2], "RNG": [2, 5], "SAM": [10], "NIN": [9], "DRG": [8], "SMN": [12],
    "BLU": [3], "COR": [3, 2], "PUP": [1], "DNC": [2], "SCH": [12, 11], "GEO": [11], "RUN": [4, 3],
}
SHIELD_JOBS = {"WAR", "WHM", "RDM", "PLD", "BLU", "BRD", "GEO"}
RANGED_SKILLS = {"RNG": [25, 26], "COR": [26]}
TWO_HANDED = {1, 4, 6, 7, 8, 10, 12}
SLOT_BITS = {"main": 0x01, "sub": 0x02, "ranged": 0x04, "head": 0x10, "body": 0x20, "hands": 0x40, "legs": 0x80,
             "feet": 0x100}
LOOK_ORDER = [("head", 0x1000), ("body", 0x2000), ("hands", 0x3000), ("legs", 0x4000), ("feet", 0x5000),
              ("main", 0x6000), ("sub", 0x7000), ("ranged", 0x8000)]
# Event costumes and race- or gender-locked outfits (from the original's deny list)
DENY_NAMES = re.compile(r"^(dream_|horror|pumpkin|trick|treat|witch|moogle|kupo|fourth_|cobra_|iron_ram|lion_|"
                        r"chocobo_shirt|tidal_|rabbit|hume_|elvaan_|tarutaru_|mithra_|galka_|gm_|sprout|seasonal|"
                        r"celebratory|wedding)"
                        r"|taru\.|elv\.|mithran|galkan|_trunks|_shorts|_maillot|_top$|_gilet|_[mf]_|_[mf]$|wivre")
AH_SHARE = 0.85   # most players wear auction house gear; the rest is quest, NM or crafted gear
ADULT_RACES = range(1, 9)
CHILD_RACES = (29, 30, 31)
NO_MAIN, NO_SUB = 0x6000, 0x7000


def sql_rows(path, table):
    rows = []
    prefix = "INSERT INTO `%s` VALUES (" % table
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith(prefix):
                continue
            body = line[len(prefix):].split(");", 1)[0]
            rows.append([p.strip().strip("'") for p in re.findall(r"'(?:[^'\\]|\\.)*'|[^,]+", body)])
    return rows


def ah_items(root):
    """Item ids the auction house lists (item_basic.aH is a category, not @NONE or 0)."""
    out = set()
    for r in sql_rows(os.path.join(root, "sql", "item_basic.sql"), "item_basic"):
        try:
            if r[8] not in ("0", "@NONE"):
                out.add(int(r[0]))
        except (ValueError, IndexError):
            pass
    return out


def load_gear(root):
    """{slot: [item]} of wearable gear up to level 99 with a model, for every item id range."""
    weapons = {int(r[0]): int(r[2]) for r in sql_rows(os.path.join(root, "sql", "item_weapon.sql"), "item_weapon")}
    listed = ah_items(root)
    gear = {k: [] for k in SLOT_BITS}
    for r in sql_rows(os.path.join(root, "sql", "item_equipment.sql"), "item_equipment"):
        itemid, name, level, ilevel, jobs, model = int(r[0]), r[1], int(r[2]), int(r[3]), int(r[4]), int(r[5])
        slot, rslot = int(r[8]), int(r[9])
        if model == 0 or model > 0x0FFF or level > 99 or level == 0:
            continue
        job_bits = jobs & ((1 << len(JOBS)) - 1)
        if job_bits == 0 or DENY_NAMES.search(name):
            continue
        if level <= 1 and bin(job_bits).count("1") >= 18 and slot & (SLOT_BITS["body"] | SLOT_BITS["head"]):
            continue  # costumes and event clothes (level 1, every job)
        for sname, bit in SLOT_BITS.items():
            if slot & bit:
                gear[sname].append({"id": itemid, "level": level, "ilevel": ilevel, "jobs": job_bits, "model": model,
                                    "covers": rslot, "skill": weapons.get(itemid, 0), "slot": slot,
                                    "ah": itemid in listed})
    return gear


def pick(rng, items, job_bit, bracket, low_span=14):
    """A random item for this job close below the bracket. At 99, item level gear counts as level 99."""
    near = [i for i in items if i["jobs"] & job_bit and bracket - low_span <= i["level"] <= bracket]
    if bracket == 99:
        top = [i for i in near if i["ilevel"] > 0]
        if top and rng.random() < 0.7:
            near = top
    if near:
        common = [i for i in near if i["ah"]]
        if common and rng.random() < AH_SHARE:
            return rng.choice(common)
        return rng.choice(near)
    wearable = [i for i in items if i["jobs"] & job_bit and i["level"] <= bracket]
    if wearable:
        best = max(i["level"] for i in wearable)
        return rng.choice([i for i in wearable if i["level"] >= best - 5])
    return None


def gear_hex(look):
    out = ""
    for sname, base in LOOK_ORDER:
        value = look.get(sname, base)
        if value < 0x1000:
            value = base + value
        out += "%02X%02X" % (value & 0xFF, value >> 8)
    return out


def outfit(rng, gear, job, bracket):
    bit = 1 << JOBS.index(job)
    look = {}
    covered = 0
    for sname in ("body", "head", "hands", "legs", "feet"):
        if (covered & SLOT_BITS[sname]) or rng.random() < (0.15 if sname == "head" else 0.04):
            continue  # some players hide their head piece or skip a slot
        item = pick(rng, gear[sname], bit, bracket)
        if item:
            look[sname] = item["model"]
            covered |= item["covers"]
    for sname in list(look):
        if covered & SLOT_BITS[sname] and sname != "body":
            del look[sname]
    skills = MAIN_SKILLS[job]
    skill = skills[0] if rng.random() < 0.7 else rng.choice(skills)
    main = pick(rng, [i for i in gear["main"] if i["skill"] == skill], bit, bracket)
    if main:
        look["main"] = main["model"]
        two_handed = main["skill"] in TWO_HANDED or main["slot"] == SLOT_BITS["main"]
        if not two_handed:
            sub = None
            if job == "NIN":
                sub = pick(rng, [i for i in gear["sub"] if i["skill"] == 9], bit, bracket)
            elif job in SHIELD_JOBS and rng.random() < 0.8:
                sub = pick(rng, [i for i in gear["sub"] if i["skill"] == 0 and i["slot"] == SLOT_BITS["sub"]], bit,
                           bracket)
            if sub:
                look["sub"] = sub["model"]
    if job in RANGED_SKILLS:
        ranged = pick(rng, [i for i in gear["ranged"] if i["skill"] in RANGED_SKILLS[job]], bit, bracket)
        if ranged:
            look["ranged"] = ranged["model"]
    return gear_hex(look)


def zone_ids(root):
    with open(os.path.join(root, "data", "enums", "zone.yaml"), encoding="utf-8") as f:
        return {str(k): int(v) for k, v in (yaml.safe_load(f).get("values") or {}).items()}


def rot_byte(radians):
    return int(round(float(radians) / (2 * math.pi) * 256)) % 256


def read_lines(root, folder, ids):
    with open(os.path.join(root, "data", "zones", folder, "zone.yaml"), encoding="utf-8") as f:
        doc = yaml.safe_load(f) or {}
    out = []
    for key in sorted(doc.get("zonelines") or {}):
        ln = doc["zonelines"][key] or {}
        frm, to, at = ln.get("from"), ln.get("to"), ln.get("at")
        if not (isinstance(frm, list) and len(frm) >= 3 and isinstance(at, list) and len(at) >= 3) or to not in ids:
            continue
        out.append({"key": key, "to": ids[to], "x": float(frm[0]), "y": float(frm[1]), "z": float(frm[2]),
                    "ax": float(at[0]), "ay": float(at[1]), "az": float(at[2]),
                    "arot": rot_byte(at[3]) if len(at) >= 4 else 0})
    return out


def build_gates(root):
    """{zone id: (folder, [gate])} for the town areas. The spot just inside a gate (px, py, pz) is where someone
    coming in through it from the other side stands: the arrival point of the line back nearest to it, and prot
    is the facing there (that line's arrival facing). arot is the facing on arrival in `to`, the other area."""
    ids = zone_ids(root)
    lines = {}
    for folder in sorted(os.listdir(os.path.join(root, "data", "zones"))):
        if folder in ids and os.path.isfile(os.path.join(root, "data", "zones", folder, "zone.yaml")):
            lines[ids[folder]] = read_lines(root, folder, ids)
    gates = {}
    for folder in TOWN_FOLDERS:
        zid = ids[folder]
        out = []
        for g in lines.get(zid, []):
            g = dict(g)
            if g["to"] == zid:
                g["px"], g["py"], g["pz"], g["prot"] = g["ax"], g["ay"], g["az"], g["arot"]
            else:
                back = [b for b in lines.get(g["to"], []) if b["to"] == zid]
                if back:
                    b = min(back, key=lambda b: (b["ax"] - g["x"]) ** 2 + (b["az"] - g["z"]) ** 2)
                    g["px"], g["py"], g["pz"], g["prot"] = b["ax"], b["ay"], b["az"], b["arot"]
            out.append(g)
        gates[zid] = (folder, out)
    return gates


def npc_looks(root):
    """citizens {race: [gear hex]} and children {race: [(face, gear hex)]} of the town areas' NPCs."""
    citizens, children = {}, {}
    for folder in TOWN_FOLDERS:
        with open(os.path.join(root, "data", "zones", folder, "npcs.yaml"), encoding="utf-8") as f:
            npcs = (yaml.safe_load(f) or {}).get("npcs") or {}
        for _nid, v in sorted(npcs.items()):
            if not isinstance(v, dict) or v.get("content") or v.get("status") != "normal":
                continue
            look = (v.get("render") or {}).get("look") or {}
            race = look.get("race")
            if look.get("type") != "equipped" or race is None:
                continue
            slots = {s: int(look.get(s) or 0) for s in ("head", "body", "hands", "legs", "feet", "main", "sub")}
            hexed = gear_hex({s: val for s, val in slots.items() if val})
            if race in CHILD_RACES:
                entry = (int(look.get("face") or 0), hexed)
                if entry not in children.setdefault(race, []):
                    children[race].append(entry)
            elif race in ADULT_RACES and slots["main"] in (0, NO_MAIN) and slots["sub"] in (0, NO_SUB):
                if hexed not in citizens.setdefault(race, []):
                    citizens[race].append(hexed)
    return citizens, children


def write_gates(gates, path):
    out = [
        "-----------------------------------",
        "-- Town life: zone lines of the town areas. Generated by tools/town_life/build_town_life_data.py",
        "-- from data/zones/<zone>/zone.yaml; do not edit by hand, run the script again.",
        "-- gates[area id] = { { to, x, y, z = the zone line in this area (walk here to leave),",
        "--                      ax, ay, az, arot = where you arrive in `to`,",
        "--                      px, py, pz, prot = the spot just inside this gate (where someone coming in stands)",
        "--                      and the facing there } }",
        "-- to == this area: a Mog House door.",
        "-----------------------------------",
        "local gates = {}",
        "",
    ]
    for zid in sorted(gates):
        folder, lst = gates[zid]
        out.append("gates[%d] = -- %s" % (zid, folder))
        out.append("{")
        for g in lst:
            inside = ", px = %.3f, py = %.3f, pz = %.3f, prot = %d" % (g["px"], g["py"], g["pz"], g["prot"]) if "px" in g else ""
            out.append("    { to = %d, x = %.3f, y = %.3f, z = %.3f, ax = %.3f, ay = %.3f, az = %.3f, arot = %d%s }, -- %s"
                       % (g["to"], g["x"], g["y"], g["z"], g["ax"], g["ay"], g["az"], g["arot"], inside, g["key"]))
        out.append("}")
        out.append("")
    out.append("return gates")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def write_looks(outfits, citizens, children, path):
    out = [
        "-----------------------------------",
        "-- Town life: looks. Generated by tools/town_life/build_town_life_data.py; do not edit by hand.",
        "-- outfits[job][bracket]: adventurer gear (32 hex digits: head body hands legs feet main sub ranged)",
        "-- citizens[race]: gear of the unarmed townspeople of the town areas",
        "-- children[race]: { face, gear } of the child NPCs of the town areas (races 29 to 31)",
        "-----------------------------------",
        "local looks = { outfits = {}, citizens = {}, children = {} }",
        "",
    ]
    for job in JOBS:
        out.append("looks.outfits.%s =" % job)
        out.append("{")
        for b in BRACKETS:
            out.append("    [%d] = { %s }," % (b, ", ".join("'%s'" % h for h in outfits[job][b])))
        out.append("}")
    out.append("")
    for race in sorted(citizens):
        out.append("looks.citizens[%d] =" % race)
        out.append("{")
        for h in citizens[race]:
            out.append("    '%s'," % h)
        out.append("}")
    out.append("")
    for race in sorted(children):
        out.append("looks.children[%d] =" % race)
        out.append("{")
        for face, h in children[race]:
            out.append("    { face = %d, gear = '%s' }," % (face, h))
        out.append("}")
    out.append("")
    out.append("return looks")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--seed", type=int, default=1219)
    a = ap.parse_args()
    root = a.root
    outdir = os.path.join(root, "modules", "local", "lua", "town_life")

    gates = build_gates(root)
    write_gates(gates, os.path.join(outdir, "gates.lua"))

    rng = random.Random(a.seed)
    gear = load_gear(root)
    outfits = {job: {b: sorted({outfit(rng, gear, job, b) for _ in range(OUTFITS_PER)}) for b in BRACKETS}
               for job in JOBS}
    citizens, children = npc_looks(root)
    write_looks(outfits, citizens, children, os.path.join(outdir, "looks.lua"))

    print("gates: %s" % ", ".join("%d %s (%d)" % (z, f, len(l)) for z, (f, l) in sorted(gates.items())))
    print("outfits: %d jobs x %d brackets" % (len(JOBS), len(BRACKETS)))
    print("citizens: %s" % ", ".join("race %d: %d" % (r, len(v)) for r, v in sorted(citizens.items())))
    print("children: %s" % ", ".join("race %d: %d" % (r, len(v)) for r, v in sorted(children.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Mob attack delay from retail captures: Mogsafe's gaps table, check 'delay'.

    python3 -I tools/mogsafe/changes/mob_data/delay/gen.py [--refresh]

LSB makes a mob's auto-attack interval its combat.delay in delay units (60 a second):
zoneutils sets the main weapon's delay from it, and CBattleEntity::GetWeaponDelay gives
mobs no Martial Arts, so hand-to-hand mobs swing at their delay too. A dual-wielding mob
adds its sub weapon's delay, so its interval is not its delay. A mob dual-wields when its
dual_wield mob mod is set (CBattleEntity::IsDualWielding), which happens in three places:
mobutils.cpp SetupJob for a NIN main job of family 172 (fomor), a Lua setMobMod of
DUAL_WIELD in its mob script, and mob_mods.dual_wield in its mobs.yaml. Each excludes it
(delay_spawns gives every spawn's main job and family).

A row is changed when all of these hold (row kind 'delay', LSB's delay outside the middle
half of retail's intervals widened by 5%, as Mogsafe lists it):

  - at least 5 fights and 50 intervals, from at least 2 captures;
  - the middle half of the intervals is narrow: (upper - lower) / median <= 0.10;
  - the new value differs from LSB's by more than 5% (else it is noise);
  - no exception (common.py), the subject is a template in the zone's mobs.yaml, no spawn
    of the template sets its own combat.delay, and neither the template, its spawns nor
    its script use dual_wield or a delay mod, and no spawn is a NIN fomor;
  - the file still holds LSB's value: the template's combat.delay equals the snapshot's,
    or the template sets none and LSB's value is the default or inherited (else
    file_differs). changed.csv's old is the file's value, or LSB's default or inherited
    value when the template sets none.

New value: the retail median rounded to the nearest 10, the form nearly every LSB delay
takes. It goes in the template's attributes.combat.delay.

Writes changed.csv and unchanged.csv beside this file.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

HERE = Path(__file__).resolve().parent
MIN_FIGHTS = 5
MIN_INTERVALS = 50
MIN_CAPTURES = 2
MAX_SPREAD = 0.10
MIN_CHANGE = 0.05

RETAIL = re.compile(r"middle half (\d+) to (\d+), median (\d+) over (\d+) rounds? in (\d+) fights?")
LSB = re.compile(r"^delay (\d+)")
DELAY_LUA = re.compile(r"DualWield|DUAL_WIELD|dual_wield|Mod\.DELAY|xi\.mod\.DELAY")


def parse(row):
    """(lower, upper, median, intervals, fights, lsb) from the row's text."""
    retail = RETAIL.search(row["retail_says"] or "")
    lsb = LSB.search(row["lsb_says"] or "")
    if not retail or not lsb:
        return None
    lower, upper, median, intervals, fights = map(int, retail.groups())
    return lower, upper, median, intervals, fights, int(lsb[1])


def new_value(median):
    return int((median + 5) // 10 * 10)


def block_text(doc, mob, section):
    start = doc._mob_line(mob, section)
    return "\n".join(doc.lines[start : doc._block_last(start) + 1])


def spawns_of(doc, subject):
    """The spawn ids whose template is subject."""
    doc._mob_line(subject, "templates")  # raises when missing
    top, _ = doc._children(-1)
    if "spawns" not in top:
        return []
    spawns, _ = doc._children(top["spawns"])
    found = []
    for spawn in spawns:
        value = doc.get(int(spawn), ["template"])
        if value and value.strip("'\"") == subject:
            found.append(int(spawn))
    return found


def script_text(folder, doc, subject, spawns):
    """The text of the template's and its spawns' mob scripts (common.mob_script)."""
    names = {subject}
    for spawn in spawns:
        value = doc.get(spawn, ["script"])
        if value:
            names.add(value.strip("'\""))
    return common.mob_scripts_text(folder, names)


def plan():
    """(changes, unchanged): changes are dicts; unchanged are (gap_id, category, reason)."""
    change = Change(HERE)
    rows = change.load("delay_gaps").records()
    jobs = {}
    for s in change.load("delay_spawns").records():
        jobs.setdefault((s["zone_id"], s["subject"]), []).append(s)
    changes, unchanged = [], []
    for row in rows:
        gap = row["gap_id"]
        if row["kind"] != "delay":
            unchanged.append((gap, row["kind"], f"{row['kind']} row: {row['lsb_says']}"))
            continue
        parsed = parse(row)
        if parsed is None:
            unchanged.append((gap, "unparsed", f"{row['lsb_says']} / {row['retail_says']}"))
            continue
        lower, upper, median, intervals, fights, lsb = parsed
        captures = len(row["capture_ids"])
        found = common.exception_for(row["zone_id"], row["subject"])
        if found:
            unchanged.append((gap, found[0], found[1]))
            continue
        if fights < MIN_FIGHTS or intervals < MIN_INTERVALS or captures < MIN_CAPTURES:
            unchanged.append((gap, "weak", f"{intervals} intervals in {fights} fights from {captures} captures"))
            continue
        if (upper - lower) / median > MAX_SPREAD:
            unchanged.append((gap, "weak", f"middle half {lower} to {upper} around median {median} is wider than 10%"))
            continue
        value = new_value(median)
        if abs(value - lsb) <= MIN_CHANGE * lsb:
            unchanged.append((gap, "weak", f"median {median} rounds to {value}, within 5% of LSB's {lsb}"))
            continue
        folder = common.zone_folder(row["zone_id"])
        doc = common.mobs_yaml(folder)
        try:
            spawns = spawns_of(doc, row["subject"])
        except Exception:
            unchanged.append((gap, "moved", f"no template {row['subject']} in {folder}/mobs.yaml"))
            continue
        if any(doc.get(s, ["attributes", "combat", "delay"]) is not None for s in spawns):
            unchanged.append((gap, "spawn_override", "a spawn sets its own combat.delay"))
            continue
        text = block_text(doc, row["subject"], "templates")
        text += "".join(block_text(doc, s, "spawns") for s in spawns)
        text += script_text(folder, doc, row["subject"], spawns)
        nin_fomor = [s["spawn_id"] for s in jobs.get((row["zone_id"], row["subject"]), [])
                     if s["main_job"] == "nin" and s["family"] == "fomor"]
        if nin_fomor:
            unchanged.append((gap, "dual_wield", f"NIN fomor spawns {nin_fomor[:3]}: SetupJob sets dual_wield"))
            continue
        if DELAY_LUA.search(text):
            unchanged.append((gap, "dual_wield", "dual_wield or a delay mod in its template, spawns or script: its interval is not its delay"))
            continue
        held = doc.get(row["subject"], ["attributes", "combat", "delay"])
        own_line = row["lsb_file"] == f"data/zones/{folder}/mobs.yaml" and "default" not in row["lsb_says"]
        if held is None and own_line:
            unchanged.append((gap, "file_differs", f"LSB set delay {lsb} in this template, the file sets none"))
            continue
        if held is not None and held not in (str(lsb), str(value)):
            unchanged.append((gap, "file_differs", f"the file holds delay {held}, the snapshot's LSB {lsb}"))
            continue
        old = lsb if held is None or held == str(value) else int(held)
        changes.append(
            {
                "gap_id": gap,
                "file": f"data/zones/{folder}/mobs.yaml",
                "folder": folder,
                "mob": row["subject"],
                "path": ["attributes", "combat", "delay"],
                "old": old,
                "new": value,
                "evidence": f"median {median}, middle half {lower} to {upper}, {intervals} intervals in {fights} fights, {captures} captures",
            }
        )
    return changes, unchanged


def main(argv):
    if "--refresh" in argv:
        print(Change(HERE).refresh_plan(), end="")
        return 0
    changes, unchanged = plan()
    written = []
    for change in changes:
        doc = common.mobs_yaml(change["folder"])
        doc.set(change["mob"], change["path"], change["new"])
        written.append(
            (change["file"], change["mob"], ".".join(change["path"]), change["old"],
             change["new"], change["gap_id"], change["evidence"])
        )
    common.save_all()
    common.write_csv(HERE / "changed.csv", ["file", "mob", "path", "old", "new", "gap_id", "evidence"], written)
    common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], sorted(unchanged))
    print(f"delay: {len(changes)} changed, {len(unchanged)} unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

#!/usr/bin/env python3
"""
Mob immunities from retail: add the immunities retail shows and LSB lacks to the
template's attributes.resists.immune_status in data/zones/<zone>/mobs.yaml.

Source: the gaps table's immunity check (snapshot immunity_gaps), against upstream LSB
8f07f3219e, and LSB's spawn rows behind it (snapshot immunity_spawns).

Threshold (a row is changed only when all hold):
  - kind retail_immune: every cast of the status on the mob, over all captures, came back
    'immune' (completely resists); none took hold, none was resisted;
  - immune in 2 fights or more (so at least 2 casts). Each fight's first cast was immune
    too, so this is not a resistance a mob builds up within one fight.
Immunity is decided by the server per cast, so no rate interval applies: one 'landed'
or 'resisted' cast anywhere makes the row 'mixed' or not retail_immune, and it stays.

Rows left unchanged (unchanged.csv), besides the shared exceptions in ../common.py:
  - every other kind of the check (auto_resist, mixed, lsb_immune, retail_resists,
    unknown, moved);
  - weak: immune in only 1 fight;
  - lua: a spawn behind the row has a Lua script that already calls addImmunity
    (lsb_spawns.fix_file), so its immunities are set up in Lua;
  - pool: the subject is a mob_pools row, not a template;
  - no_template: the spawns name only a script, which sets the mob up (battlefield mobs);
  - spawn_override: a spawn behind the row sets its own immune_status, which would hide
    the template's.

immune_status replaces the inherited value rather than adding to it
(src/map/data/shared_types/mob_attributes/dataset.h, applyOverrides). data/ecosystems.yaml
sets no immune_status for any ecosystem, family or species, so the template's own list
is the whole inherited value. The new list is the template's existing list plus the new
bits, ordered by their data/enums/immunity.yaml value.

    python3 -I tools/mogsafe/changes/mob_data/immunity/gen.py [--refresh]
"""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

PATH = ["attributes", "resists", "immune_status"]
MIN_FIGHTS = 2
MIN_CASTS = 2
RETAIL_SAYS = re.compile(r"^immune: (\d+) casts? in (\d+) fights?, none took hold or resisted")


def immunity_order():
    """{bit name: value} from data/enums/immunity.yaml."""
    order = {}
    for line in (common.ROOT / "data" / "enums" / "immunity.yaml").read_text().splitlines():
        match = re.match(r"^  ([a-z_]+):\s+(0x[0-9A-Fa-f]+)", line)
        if match:
            order[match[1]] = int(match[2], 16)
    return order


def parse_list(text):
    """The names of a flow list value such as '[gravity, bind]'; [] for None."""
    if text is None:
        return []
    text = text.strip()
    if not (text.startswith("[") and text.endswith("]")):
        raise ValueError(f"immune_status is not a flow list: {text}")
    return [name.strip().strip("'\"") for name in text[1:-1].split(",") if name.strip()]


def retail_counts(row):
    """(immune casts, immune fights) from retail_says, or None when it does not parse."""
    match = RETAIL_SAYS.match(row["retail_says"] or "")
    if not match:
        return None
    return int(match[1]), int(match[2])


def classify(row, spawns):
    """(category, reason) when the row stays unchanged, else None."""
    if row["kind"] != "retail_immune":
        return (row["kind"], f"kind {row['kind']}: LSB says {row['lsb_says']}; retail {row['retail_says']}")
    counts = retail_counts(row)
    if counts is None:
        return ("weak", f"retail_says does not parse: {row['retail_says']}")
    casts, fights = counts
    if fights < MIN_FIGHTS or casts < MIN_CASTS:
        return ("weak", f"immune {casts} casts in {fights} fights; needs {MIN_FIGHTS} fights")
    folder = common.zone_folder(row["zone_id"])
    found = common.zone_exception(folder)
    if found:
        return found
    if not any(common.template_of(folder, mob) for mob in row["mob_ids"]):
        return ("no_template", "its spawns have no template: the script sets the mob up")
    found = common.template_exception(folder, row["subject"])
    if found:
        return found
    rows = [spawns.get(mob) for mob in row["mob_ids"]]
    if any(s is None for s in rows):
        return ("moved", "a spawn behind the row is not in immunity_spawns")
    if any(s["pool_id"] is not None for s in rows):
        return ("pool", "the subject is a mob_pools row")
    lua = sorted({s["fix_file"] for s in rows if s["fix_file"].endswith(".lua")})
    if lua:
        return ("lua", f"its script calls addImmunity: {', '.join(lua)}")
    doc = common.mobs_yaml(folder)
    for mob in row["mob_ids"]:
        if common.template_of(folder, mob) != row["subject"]:
            return ("moved", f"spawn {mob} uses another template in our tree")
        if doc.get(mob, PATH) is not None:
            return ("spawn_override", f"spawn {mob} sets its own immune_status")
    return None


def load():
    change = Change(HERE)
    gaps = change.load("immunity_gaps").records()
    spawns = {s["spawn_id"]: s for s in change.load("immunity_spawns").records()}
    return gaps, spawns


def plan(gaps, spawns):
    """({(folder, subject): [rows to add]}, [(row, category, reason)])."""
    add, unchanged = {}, []
    for row in gaps:
        found = classify(row, spawns)
        if found:
            unchanged.append((row, *found))
            continue
        key = (common.zone_folder(row["zone_id"]), row["subject"])
        add.setdefault(key, []).append(row)
    return add, unchanged


def main(argv):
    if "--refresh" in argv:
        print(Change(HERE).refresh_plan(), end="")
        return 0
    order = immunity_order()
    gaps, spawns = load()
    add, unchanged = plan(gaps, spawns)
    changed = []
    for (folder, subject), rows in sorted(add.items()):
        doc = common.mobs_yaml(folder)
        current = parse_list(doc.get(subject, PATH))
        bits = {row["item"] for row in rows}
        # LSB lacked every one of these bits (lsb_says 'not immune'), so the list before
        # this change is the current one without them, also when gen.py runs again.
        old = [name for name in current if name not in bits]
        unknown = bits - set(order)
        if unknown:
            raise SystemExit(f"{folder}/{subject}: bits not in immunity.yaml: {unknown}")
        new = sorted(set(old) | bits, key=lambda name: order[name])
        if new != current:
            doc.set(subject, PATH, new)
        evidence = "; ".join(
            f"{row['gap_id']}: {row['retail_says']} ({len(row['capture_ids'])} captures)"
            for row in sorted(rows, key=lambda r: r["gap_id"])
        )
        changed.append(
            (
                f"data/zones/{folder}/mobs.yaml",
                subject,
                ".".join(PATH),
                "[" + ", ".join(old) + "]" if old else "(none)",
                "[" + ", ".join(new) + "]",
                evidence,
            )
        )
    common.save_all()
    common.write_csv(
        HERE / "changed.csv",
        ["file", "template", "key", "old", "new", "evidence"],
        changed,
    )
    common.write_csv(
        HERE / "unchanged.csv",
        ["gap_id", "category", "reason"],
        sorted((row["gap_id"], category, reason) for row, category, reason in unchanged),
    )
    print(f"immunity: {len(changed)} templates changed, {len(unchanged)} gap rows unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

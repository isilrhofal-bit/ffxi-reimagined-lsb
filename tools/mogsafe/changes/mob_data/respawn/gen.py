#!/usr/bin/env python3
"""
Mob respawn times from retail captures: Mogsafe's gaps table, check 'respawn'.

    python3 -I tools/mogsafe/changes/mob_data/respawn/gen.py [--refresh]

LSB brings a mob on a timer back between its respawn and respawn + 30 s after its defeat
(lsb_respawns; the gap view compares each return with that window). A retail return is
the time from a kept defeat to the mob's next appearance alive in view, so a return can
only look later than the real one (the mob may come back out of view), never sooner.
Only rows where retail brought the mob back sooner than LSB can are acted on.

A row is changed when all of these hold:

  - row kind 'respawn' with kills back sooner than LSB's window;
  - every spawn of the template, captured or not (respawn_spawns), has LSB state 'timer'
    and the same respawn (not bound to a slot, placeholder, time window or weather), and
    every spawn of it in the tree is one of them;
  - the file still holds that respawn where it is set (else file_differs: something
    changed it since the snapshot's LSB load);
  - at least 10 kills from at least 2 captures;
  - no exception (common.py), the template exists in the zone's mobs.yaml, and either
    the template sets attributes.spawn.respawn and no spawn of it overrides that, or
    every spawn of it sets its own respawn to the same value;
  - the new respawn is at most 95% of LSB's.

Soonest reliable return S (RETURN_POINT = "soonest"): the k-th soonest return,
k = max(2, ceil(5% of the kills)), so the 5th percentile but never the single soonest
kill. LSB has no variance, so the mob always comes back at retail's low end. To use
the median return instead, set RETURN_POINT to "median" and re-run. New respawn: S in
whole seconds rounded down to a multiple of 10, so LSB brings the mob back no later
than retail's soonest reliable return. It goes where LSB sets the respawn (template or spawns).

no_timer rows (scripted, lottery, windowed or placeholder mobs, NMs among them), bound
and unknown rows, and rows where retail is only later are listed and not changed: no
timer or window is invented for them.

Writes changed.csv and unchanged.csv beside this file.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

HERE = Path(__file__).resolve().parent
MIN_KILLS = 10
MIN_CAPTURES = 2
MAX_RATIO = 0.95
PATH = ["attributes", "spawn", "respawn"]
RETURN_POINT = "soonest"  # or "median"; see the docstring


def soonest_reliable(returns):
    """S in ms: the k-th soonest return, k = max(2, ceil(5% of kills)); or the median."""
    if RETURN_POINT == "median":
        return returns["q50"]
    k = max(2, math.ceil(0.05 * returns["kills"]))
    if k <= len(returns["soonest"]):
        return returns["soonest"][k - 1]
    return returns["q05"]


def new_respawn(ms):
    return int(ms // 1000) // 10 * 10


def spawns_of(doc, subject):
    doc._mob_line(subject, "templates")  # raises when missing
    top, _ = doc._children(-1)
    if "spawns" not in top:
        return []
    spawns, _ = doc._children(top["spawns"])
    return [
        int(s) for s in spawns
        if (doc.get(int(s), ["template"]) or "").strip("'\"") == subject
    ]


def plan():
    change = Change(HERE)
    rows = change.load("respawn_gaps").records()
    returns = {(r["zone_id"], r["subject"]): r for r in change.load("respawn_returns").records()}
    all_spawns = {}
    for s in change.load("respawn_spawns").records():
        all_spawns.setdefault((s["zone_id"], s["subject"]), []).append(s)
    changes, unchanged = [], []
    for row in rows:
        gap = row["gap_id"]
        if row["kind"] != "respawn":
            unchanged.append((gap, row["kind"], f"{row['lsb_says']}; retail {row['retail_says']}"))
            continue
        if "at the soonest" not in (row["retail_says"] or ""):
            unchanged.append((gap, "later", f"retail only later: {row['retail_says']}; a later return may be one seen late"))
            continue
        found = common.exception_for(row["zone_id"], row["subject"])
        if found:
            unchanged.append((gap, found[0], found[1]))
            continue
        r = returns.get((row["zone_id"], row["subject"]))
        if r is None:
            unchanged.append((gap, "weak", "no returns in respawn_returns"))
            continue
        if r["states"] != ["timer"] or len(r["lsbs"]) != 1 or r["lsbs"][0] <= 0:
            unchanged.append((gap, "bound", f"LSB states {r['states']} respawns {r['lsbs']} {'; '.join(n for n in r['notes'] if n)}"))
            continue
        lsb = r["lsbs"][0]
        every = all_spawns.get((row["zone_id"], row["subject"]), [])
        off_timer = [s for s in every if s["state"] != "timer" or s["lsb"] != lsb]
        if not every or off_timer:
            unchanged.append((gap, "bound", "spawns not on its one LSB timer: " + ", ".join(
                f"{s['spawn_id']} {s['state']} {s['lsb']} {s['note']}".strip() for s in off_timer[:5])))
            continue
        if r["kills"] < MIN_KILLS or r["captures"] < MIN_CAPTURES:
            unchanged.append((gap, "weak", f"{r['kills']} kills from {r['captures']} captures"))
            continue
        s = soonest_reliable(r)
        value = new_respawn(s)
        evidence = f"soonest reliable {s / 1000:.1f} s (soonest {r['least'] / 1000:.1f}, median {r['q50'] / 1000:.1f}) over {r['kills']} kills from {r['captures']} captures"
        if value > MAX_RATIO * lsb:
            unchanged.append((gap, "weak", f"{evidence}: {value} s is within 5% of LSB's {lsb}"))
            continue
        folder = common.zone_folder(row["zone_id"])
        doc = common.mobs_yaml(folder)
        try:
            spawns = spawns_of(doc, row["subject"])
        except Exception:
            unchanged.append((gap, "moved", f"no template {row['subject']} in {folder}/mobs.yaml"))
            continue
        unknown = sorted(set(spawns) - {s["spawn_id"] for s in every})
        if unknown:
            unchanged.append((gap, "moved", f"spawns {unknown[:5]} of the template are not in respawn_spawns"))
            continue
        own = {sp: doc.get(sp, PATH) for sp in spawns}
        if all(v is not None for v in own.values()) and spawns:
            if len(set(own.values())) != 1:
                unchanged.append((gap, "spawn_override", f"its spawns set different respawns {sorted(set(own.values()))}"))
                continue
            targets = [(sp, "spawns") for sp in spawns]
        elif any(v is not None for v in own.values()):
            unchanged.append((gap, "spawn_override", "some spawns set their own respawn"))
            continue
        elif doc.get(row["subject"], PATH) is not None:
            targets = [(row["subject"], "templates")]
        else:
            unchanged.append((gap, "inherited", "the template sets no respawn of its own"))
            continue
        held = {doc.get(mob, PATH, section=section) for mob, section in targets}
        if held not in ({str(lsb)}, {str(value)}):
            unchanged.append((gap, "file_differs", f"the file holds {sorted(held)}, the snapshot's LSB {lsb}"))
            continue
        for mob, section in targets:
            file_value = int(doc.get(mob, PATH, section=section))
            changes.append(
                {
                    "gap_id": gap,
                    "file": f"data/zones/{folder}/mobs.yaml",
                    "folder": folder,
                    "mob": mob,
                    "section": section,
                    "old": file_value if file_value != value else lsb,
                    "new": value,
                    "evidence": evidence,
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
        doc.set(change["mob"], PATH, change["new"], section=change["section"])
        written.append(
            (change["file"], change["mob"], ".".join(PATH), change["old"],
             change["new"], change["gap_id"], change["evidence"])
        )
    common.save_all()
    common.write_csv(HERE / "changed.csv", ["file", "mob", "path", "old", "new", "gap_id", "evidence"], written)
    common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], sorted(unchanged))
    print(f"respawn: {len(changes)} values changed ({len({c['gap_id'] for c in changes})} rows), {len(unchanged)} rows unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

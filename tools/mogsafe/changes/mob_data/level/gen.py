#!/usr/bin/env python3
"""
Mob levels from retail: widen a spawn's `level: [lo, hi]` in mobs.yaml to the levels
retail reports outside it.

Source: the gaps table's level rows (level_gaps) and, per spawn and level, the retail
reports behind them (level_reports), built as Mogsafe's gap_level view builds them: no
Flagged capture, one report per mob, level and 10-minute window, a widescan or /check
name that matches the LSB spawn.

Groups: the spawns of one template in one zone that share one LSB range are one group,
because LSB says they are one population. Every spawn of the template with that range
in the zone's mobs.yaml is changed together, captured or not.

Thresholds, per group and level outside LSB's range:
  - at least 3 reports (distinct 10-minute windows),
  - from at least 2 captures,
  - at least 5% of the group's reports at any level.
A level that passes is accepted. The new range is the LSB range widened to the accepted
levels; it is never narrowed. A widening that would add a level retail never reported
(a hole between LSB's range and the accepted level) is not made: the group is listed.

Unchanged and listed in unchanged.csv:
  - the exceptions in ../common.py (instance, dynamis, era, battlefield, moved);
  - kind unknown and any spawn whose level Lua sets (lsb_levels.lua_file): Lua sets it
    (assault adjustMobLevel, experimental battlefields), no plain constant to change;
  - kind no_level: LSB gives the spawn no range at all, so the level comes from
    somewhere other than mobs.yaml;
  - groups with no accepted level (weak), with a hole (noncontiguous), or whose file
    holds neither the snapshot's LSB range nor the new one (file_differs).

Group members come from level_spawns (lsb_levels at the gaps' LSB load), so the old value
in changed.csv is LSB's and a re-run on an edited tree gives the same result.

    python3 -I tools/mogsafe/changes/mob_data/level/gen.py [--dry-run]
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

MIN_REPORTS = 3
MIN_CAPTURES = 2
MIN_SHARE = 0.05



def parse_range(text):
    if not text:
        return None
    numbers = [int(n) for n in re.findall(r"-?\d+", text)]
    return tuple(numbers) if len(numbers) == 2 else None


def load():
    change = Change(HERE)
    gaps = change.load("level_gaps").records()
    reports = change.load("level_reports").records()
    spawns = change.load("level_spawns").records()
    return gaps, reports, spawns


def accepted_levels(lo, hi, counts):
    """
    counts: {level: (reports, set of capture ids)} for one group.
    Returns (accepted levels outside lo..hi, total reports, detail text).
    """
    total = sum(n for n, _ in counts.values())
    accepted = []
    for level, (n, caps) in sorted(counts.items()):
        if lo <= level <= hi:
            continue
        if n >= MIN_REPORTS and len(caps) >= MIN_CAPTURES and n >= MIN_SHARE * total:
            accepted.append(level)
    detail = ", ".join(
        f"{level}: {n} reports/{len(caps)} captures"
        for level, (n, caps) in sorted(counts.items())
    )
    return accepted, total, detail


def derive():
    """(changes, unchanged): the planned level edits and the rows left as they are."""
    gaps, reports, spawns = load()
    lsb_spawns = defaultdict(list)
    for row in spawns:
        lsb_spawns[(row["zone_id"], row["subject"])].append(row)
    by_subject = defaultdict(list)
    for row in reports:
        by_subject[(row["zone_id"], row["subject"])].append(row)

    changes = []
    unchanged = []
    for gap in gaps:
        gap_id = gap["gap_id"]
        zone_id, subject = gap["zone_id"], gap["subject"]
        if gap["kind"] == "unknown":
            unchanged.append((gap_id, "lua", f"Lua sets the level: {gap['lsb_says']}"))
            continue
        found = common.exception_for(zone_id, subject)
        if found:
            unchanged.append((gap_id, found[0], found[1]))
            continue
        if gap["kind"] == "no_level":
            unchanged.append(
                (gap_id, "no_level", f"LSB sets no range; retail: {gap['retail_says']}")
            )
            continue

        folder = common.zone_folder(zone_id)
        doc = common.mobs_yaml(folder)
        rows = by_subject.get((zone_id, subject), [])
        if any(r["lua_file"] for r in rows):
            unchanged.append((gap_id, "lua", "a spawn's level is set by " + next(r["lua_file"] for r in rows if r["lua_file"])))
            continue
        groups = defaultdict(lambda: defaultdict(lambda: [0, set()]))
        for row in rows:
            cell = groups[(row["lo"], row["hi"])][row["level"]]
            cell[0] += row["reports"]
            cell[1].update(row["capture_ids"])
        any_changed = False
        notes = []
        for (lo, hi), cells in sorted(groups.items()):
            counts = {level: (n, caps) for level, (n, caps) in cells.items()}
            if not any(not lo <= level <= hi for level in counts):
                continue
            accepted, total, detail = accepted_levels(lo, hi, counts)
            label = f"LSB {lo}-{hi}"
            if not accepted:
                notes.append(("weak", f"{label}: no level passes ({detail})"))
                continue
            new_lo, new_hi = min([lo] + accepted), max([hi] + accepted)
            added = [l for l in range(new_lo, new_hi + 1) if not lo <= l <= hi]
            holes = [l for l in added if l not in counts]
            if holes:
                notes.append(("noncontiguous", f"{label}: widening to {new_lo}-{new_hi} adds unreported {holes} ({detail})"))
                continue
            members = sorted(
                s["spawn_id"] for s in lsb_spawns.get((zone_id, subject), [])
                if (s["lo"], s["hi"]) == (lo, hi) and not s["lua_file"]
            )
            differs = [
                s for s in members
                if parse_range(doc.get(s, ["level"])) not in ((lo, hi), (new_lo, new_hi))
            ]
            if differs or not members:
                notes.append(("file_differs", f"{label}: spawns {differs} hold neither {lo}-{hi} nor {new_lo}-{new_hi} in the file"))
                continue
            caps = set()
            for level in accepted:
                caps |= counts[level][1]
            evidence = (
                f"{gap_id}; accepted {accepted} of {total} reports; {detail}; "
                f"captures {sorted(caps)[:5]}"
            )
            for spawn in members:
                changes.append({
                    "file": f"data/zones/{folder}/mobs.yaml",
                    "folder": folder,
                    "spawn": spawn,
                    "template": subject,
                    "old": [lo, hi],
                    "new": [new_lo, new_hi],
                    "gap_id": gap_id,
                    "evidence": evidence,
                })
            any_changed = True
        for category, text in notes:
            unchanged.append((gap_id, category, text))
        if not any_changed and not notes:
            unchanged.append((gap_id, "weak", "no outside report in the matched spawns"))
    return changes, unchanged


def main(argv):
    dry = "--dry-run" in argv
    changes, unchanged = derive()
    for item in changes:
        doc = common.mobs_yaml(item["folder"])
        doc.set(item["spawn"], ["level"], item["new"])
    if not dry:
        saved = common.save_all()
        common.write_csv(
            HERE / "changed.csv",
            ["file", "spawn", "template", "path", "old", "new", "evidence"],
            [
                (c["file"], c["spawn"], c["template"], "level",
                 f"[{c['old'][0]}, {c['old'][1]}]", f"[{c['new'][0]}, {c['new'][1]}]",
                 c["evidence"])
                for c in changes
            ],
        )
        common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], unchanged)
        print(f"{len(saved)} files saved")
    groups = {(c["gap_id"], tuple(c["old"])) for c in changes}
    print(f"{len(changes)} spawns changed in {len(groups)} groups of "
          f"{len({c['gap_id'] for c in changes})} gap rows; {len(unchanged)} unchanged entries")
    tally = defaultdict(int)
    for _, category, _ in unchanged:
        tally[category] += 1
    print(dict(sorted(tally.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

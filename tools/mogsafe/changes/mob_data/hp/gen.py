#!/usr/bin/env python3
"""
Mob max HP from retail: set a template's `attributes.stats.hp` where retail kills give
one HP for the mob and LSB's differs.

How LSB sets HP (src/map/utils/mobutils.cpp CalcStats, zoneutils.cpp): stats.hp, merged
ecosystem > family > species > template > spawn, replaces the job formula with one flat
value at every level. Without it HP comes from the job formula of level and jobs.
mob_mods.hp_scale exists in data/enums/mob_mod.yaml but no C++ or Lua reads it, so LSB
has no per-mob scale of the formula. A flat value is therefore the only HP setting, and
it is written only where one value is right at every level the mob spawns at.

Source: the gaps table's hp rows (hp_gaps) and, for each of their subjects, every level
with retail kills (hp_levels): the median of the kills' least and most max HP (mlo, mhi),
the kills, and LSB's HP at that level, built as the gap_hp view builds them.

Thresholds:
  - a level counts when it has 5 or more kills and its median range is narrow:
    (mhi - mlo) / mid <= 5%, mid = (mlo + mhi) / 2;
  - a level rules LSB out when it counts, half or more of its kills rule LSB's value out
    (Mogsafe's per-kill test, LSB under 98% of the kill's least or over 102% of its most),
    and LSB's value lies outside the median range widened by 2%;
  - the levels that count must agree: each mid within 5% of the kill-weighted mean of
    the mids. The new value is that mean, rounded to a whole HP.
  - the mob needs one or more levels that rule LSB out.

Where it is written: the template's attributes.stats.hp, when either
  - LSB already gives the template a flat stats.hp (state set at every level), or
  - LSB uses the job formula, every spawn of the template in the zone's mobs.yaml spawns
    at one and the same level, and every retail kill is at that level.

Unchanged and listed in unchanged.csv: the exceptions in ../common.py; kind unknown and
state unknown (Lua sets the HP); spawns of one template with differing LSB HP; formula
mobs over several levels (formula_levels: no per-mob scale in LSB); flat HP set per spawn
or not on the template (hp_source); levels that disagree; weak evidence; a file whose
value is neither LSB's nor the new one (file_differs).

    python3 -I tools/mogsafe/changes/mob_data/hp/gen.py [--dry-run]
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

MIN_KILLS = 5
MAX_SPREAD = 0.05
MIN_OUT_SHARE = 0.5
AGREE = 0.05
HP_PATH = ["attributes", "stats", "hp"]

SPAWN_LINE = re.compile(r"^  (\d+):\s*$")
TEMPLATE_LINE = re.compile(r"^    template:\s+(\S+)\s*$")


def spawns_by_template(doc):
    """{template: [spawn id, ...]} from the spawns: section's text."""
    out = defaultdict(list)
    in_spawns = False
    current = None
    for line in doc.lines:
        if line.startswith("spawns:"):
            in_spawns = True
            continue
        if in_spawns and line and not line[0].isspace() and not line.startswith("#"):
            in_spawns = False
        if not in_spawns:
            continue
        match = SPAWN_LINE.match(line)
        if match:
            current = int(match[1])
            continue
        match = TEMPLATE_LINE.match(line)
        if match and current is not None:
            out[match[1].strip("'\"")].append(current)
    return out


def parse_range(text):
    numbers = [int(n) for n in re.findall(r"-?\d+", text or "")]
    return tuple(numbers) if len(numbers) == 2 else None


def level_stats(row):
    mid = (row["mlo"] + row["mhi"]) / 2
    lsbs = [v for v in row["lsbs"] if v >= 0]
    counts = row["kills"] >= MIN_KILLS and mid > 0 and (row["mhi"] - row["mlo"]) / mid <= MAX_SPREAD
    rules_out = (
        counts
        and len(lsbs) == 1
        and row["out"] >= MIN_OUT_SHARE * row["kills"]
        and (lsbs[0] < row["mlo"] * 0.98 or lsbs[0] > row["mhi"] * 1.02)
    )
    return mid, lsbs, counts, rules_out


def derive():
    change = Change(HERE)
    gaps = change.load("hp_gaps").records()
    levels = defaultdict(list)
    for row in change.load("hp_levels").records():
        levels[(row["zone_id"], row["subject"])].append(row)

    by_subject = defaultdict(list)
    for gap in gaps:
        by_subject[(gap["zone_id"], gap["subject"])].append(gap)

    changes, unchanged = [], []
    for (zone_id, subject), rows in sorted(by_subject.items()):
        ids = [g["gap_id"] for g in rows]

        def skip(category, reason):
            for gap_id in ids:
                unchanged.append((gap_id, category, reason))

        found = common.exception_for(zone_id, subject)
        if found:
            skip(*found)
            continue
        if any(g["kind"] == "unknown" for g in rows):
            unknown = next(g for g in rows if g["kind"] == "unknown")
            skip("lua", unknown["lsb_says"])
            continue
        lv = levels.get((zone_id, subject), [])
        states = {s for r in lv for s in r["states"]}
        if "unknown" in states or "" in states:
            skip("lua", f"LSB HP states {sorted(states)}")
            continue
        stats = {r["level"]: (r,) + level_stats(r) for r in lv}
        if any(len(s[2]) > 1 for s in stats.values()):
            skip("spawns_differ", "the template's spawns have different LSB HP at one level")
            continue
        counted = {lvl: s for lvl, s in stats.items() if s[3]}
        ruling = sorted(lvl for lvl, s in stats.items() if s[4])
        if not ruling:
            detail = "; ".join(
                f"L{lvl}: {s[0]['kills']} kills, HP {s[0]['mlo']}-{s[0]['mhi']}, LSB {s[2]}, out {s[0]['out']}"
                for lvl, s in sorted(stats.items())
            )
            skip("weak", f"no level with {MIN_KILLS}+ kills, a narrow range and LSB ruled out: {detail}")
            continue
        total = sum(s[0]["kills"] for s in counted.values())
        pooled = sum(s[1] * s[0]["kills"] for s in counted.values()) / total
        far = [lvl for lvl, s in counted.items() if abs(s[1] - pooled) > AGREE * pooled]
        if far:
            detail = ", ".join(f"L{lvl} {round(s[1])}" for lvl, s in sorted(counted.items()))
            skip("levels_disagree", f"retail HP differs by level ({detail}); one flat value cannot fit")
            continue
        new = round(pooled)

        folder = common.zone_folder(zone_id)
        doc = common.mobs_yaml(folder)
        spawns = spawns_by_template(doc).get(subject, [])
        template_hp = doc.get(subject, HP_PATH)
        spawn_hp = [s for s in spawns if doc.get(s, HP_PATH) is not None]
        if spawn_hp:
            skip("hp_source", f"spawns {spawn_hp[:5]} set their own stats.hp")
            continue
        lsb_values = {s[2][0] for s in stats.values()}
        if states == {"set"}:
            if len(lsb_values) != 1:
                skip("spawns_differ", f"flat LSB HP differs by level: {sorted(lsb_values)}")
                continue
            old = lsb_values.pop()
            if template_hp is None:
                skip("hp_source", "LSB's flat HP is not the template's stats.hp")
                continue
        elif states == {"default"}:
            ranges = {parse_range(doc.get(s, ["level"])) for s in spawns}
            single = {r[0] for r in ranges if r and r[0] == r[1]}
            if len(ranges) != 1 or len(single) != 1 or set(stats) != single:
                skip(
                    "formula_levels",
                    f"job formula over levels {sorted(stats)} (spawn ranges {sorted(r for r in ranges if r)}); "
                    "LSB has no per-mob HP scale (mob_mods.hp_scale is not read)",
                )
                continue
            old = None
        else:
            skip("spawns_differ", f"LSB HP states {sorted(states)}")
            continue
        if template_hp is not None and int(template_hp) not in (new, old):
            skip(
                "file_differs",
                f"template stats.hp is {template_hp} but LSB's HP at its levels is {old}: "
                "something else (mods, Lua) changes it, or the file is neither LSB's nor the new value",
            )
            continue
        old_text = str(old) if old is not None else "formula " + ", ".join(
            f"L{lvl} {s[2][0]}" for lvl, s in sorted(stats.items())
        )
        evidence = "; ".join(
            f"L{lvl}: {s[0]['kills']} kills, median HP {s[0]['mlo']}-{s[0]['mhi']}, "
            f"{s[0]['out']} rule LSB {s[2][0]} out"
            for lvl, s in sorted(counted.items())
        )
        captures = sorted({c for s in counted.values() for c in s[0]["capture_ids"]})
        changes.append({
            "file": f"data/zones/{folder}/mobs.yaml",
            "folder": folder,
            "template": subject,
            "old": old_text,
            "new": new,
            "gap_id": ",".join(ids),
            "evidence": f"{','.join(ids)}; {evidence}; captures {captures[:5]}",
        })
    return changes, unchanged


def main(argv):
    dry = "--dry-run" in argv
    changes, unchanged = derive()
    for item in changes:
        common.mobs_yaml(item["folder"]).set(item["template"], HP_PATH, item["new"])
    if not dry:
        saved = common.save_all()
        common.write_csv(
            HERE / "changed.csv",
            ["file", "template", "path", "old", "new", "evidence"],
            [(c["file"], c["template"], ".".join(HP_PATH), c["old"], c["new"], c["evidence"]) for c in changes],
        )
        common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], unchanged)
        print(f"{len(saved)} files saved")
    tally = defaultdict(int)
    for _, category, _ in unchanged:
        tally[category] += 1
    print(f"{len(changes)} templates changed; {len(unchanged)} gap rows unchanged")
    print(dict(sorted(tally.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

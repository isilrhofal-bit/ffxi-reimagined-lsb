"""
Check the level change: every spawn of level_spawns holds either LSB's range or the
range the snapshots give it, and every changed.csv line holds in the tree.

The expected range is worked out here from the snapshot rows on their own, not through
gen.py: per (zone, template, LSB range), each level outside the range with 3 or more
reports, 2 or more captures and 5% or more of the group's reports widens it, unless the
widening would take in a level with no report at all.
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402


def rows(name):
    snap = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(snap["columns"], row)) for row in snap["rows"]]


def file_range(doc, spawn):
    text = doc.get(spawn, ["level"])
    numbers = [int(n) for n in re.findall(r"-?\d+", text or "")]
    return tuple(numbers) if len(numbers) == 2 else None


def expected_ranges():
    """{spawn id: (lo, hi)} for every spawn whose range the snapshots widen."""
    gaps = {
        (g["zone_id"], g["subject"])
        for g in rows("level_gaps")
        if g["kind"] == "retail_level" and not common.exception_for(g["zone_id"], g["subject"])
    }
    reports = rows("level_reports")
    lua_subjects = {(r["zone_id"], r["subject"]) for r in reports if r["lua_file"]}
    counts = defaultdict(lambda: defaultdict(lambda: [0, set()]))
    for r in reports:
        key = (r["zone_id"], r["subject"], r["lo"], r["hi"])
        counts[key][r["level"]][0] += r["reports"]
        counts[key][r["level"]][1].update(r["capture_ids"])
    out = {}
    spawns = rows("level_spawns")
    for (zone, subject, lo, hi), levels in counts.items():
        if (zone, subject) not in gaps or (zone, subject) in lua_subjects:
            continue
        total = sum(n for n, _ in levels.values())
        accepted = [
            level for level, (n, caps) in levels.items()
            if not lo <= level <= hi and n >= 3 and len(caps) >= 2 and n >= 0.05 * total
        ]
        if not accepted:
            continue
        new = (min([lo] + accepted), max([hi] + accepted))
        if any(level not in levels for level in range(new[0], new[1] + 1) if not lo <= level <= hi):
            continue
        for s in spawns:
            if (s["zone_id"], s["subject"], s["lo"], s["hi"]) == (zone, subject, lo, hi) and not s["lua_file"]:
                out[s["spawn_id"]] = new
    return out


def check():
    problems = []
    docs = {}

    def doc_for(folder):
        if folder not in docs:
            docs[folder] = MobsYaml.from_file(common.ZONES_DIR / folder / "mobs.yaml")
        return docs[folder]

    expected = expected_ranges()
    checked = 0
    for s in rows("level_spawns"):
        folder = common.zone_folder(s["zone_id"])
        path = common.ZONES_DIR / folder / "mobs.yaml"
        if not path.exists():
            problems.append(f"{s['spawn_id']}: no {path}")
            continue
        try:
            actual = file_range(doc_for(folder), s["spawn_id"])
        except Exception as exc:
            problems.append(f"{folder} {s['spawn_id']}: cannot read its level ({exc})")
            continue
        want = expected.get(s["spawn_id"], (s["lo"], s["hi"]))
        if s["spawn_id"] in expected:
            checked += 1
        if actual != want and not (s["lo"] == s["hi"] == 0 and actual is None):
            problems.append(f"{folder} {s['spawn_id']}: level {actual}, snapshots give {want}")

    for line in common.read_csv(HERE / "changed.csv"):
        folder = line["file"].split("/")[2]
        actual = file_range(doc_for(folder), int(line["spawn"]))
        want = tuple(int(n) for n in re.findall(r"\d+", line["new"]))
        if actual != want:
            problems.append(f"changed.csv {line['spawn']}: file has {actual}, listed {want}")
        if expected.get(int(line["spawn"])) != want:
            problems.append(f"changed.csv {line['spawn']}: snapshots give {expected.get(int(line['spawn']))}")
    return problems, checked


if __name__ == "__main__":
    found, count = check()
    print(f"{count} checked, {len(found)} problems")
    for p in found[:50]:
        print(p)
    sys.exit(1 if found else 0)
    sys.exit(1 if found else 0)

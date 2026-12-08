"""
Check the HP change: each changed template's stats.hp equals the kill-weighted mean of the
retail median HP over its levels with 5 or more kills and a narrow range (hp_levels),
worked out here from the snapshot on its own; one of those levels rules LSB out; and every
changed.csv line holds in the tree. Templates of the hp gaps not in changed.csv for which
LSB used the job formula must still have no stats.hp.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402

PATH = ["attributes", "stats", "hp"]


def rows(name):
    snap = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(snap["columns"], row)) for row in snap["rows"]]


def check():
    problems = []
    docs = {}

    def get(folder, template):
        if folder not in docs:
            docs[folder] = MobsYaml.from_file(common.ZONES_DIR / folder / "mobs.yaml")
        value = docs[folder].get(template, PATH)
        return int(value) if value is not None else None

    levels = defaultdict(list)
    for r in rows("hp_levels"):
        levels[(r["zone_id"], r["subject"])].append(r)
    folders = {v: k for k, v in common.zone_folders().items()}

    # subjects gen.py lists as moved (no such template in our tree) cannot be read
    moved = set()
    for line in common.read_csv(HERE / "unchanged.csv"):
        if line["category"] == "moved":
            _, zone, subject, _ = line["gap_id"].split("/", 3)
            moved.add((int(zone), subject))

    changed = {}
    for line in common.read_csv(HERE / "changed.csv"):
        folder = line["file"].split("/")[2]
        zone = folders[folder]
        changed[(zone, line["template"])] = int(line["new"])
        good = []
        for r in levels[(zone, line["template"])]:
            mid = (r["mlo"] + r["mhi"]) / 2
            if r["kills"] >= 5 and (r["mhi"] - r["mlo"]) / mid <= 0.05:
                good.append((mid, r))
        want = round(sum(m * r["kills"] for m, r in good) / sum(r["kills"] for _, r in good)) if good else None
        ruled = any(
            r["out"] * 2 >= r["kills"] and any(
                v >= 0 and (v < r["mlo"] * 0.98 or v > r["mhi"] * 1.02) for v in r["lsbs"]
            )
            for _, r in good
        )
        actual = get(folder, line["template"])
        if actual != int(line["new"]):
            problems.append(f"{folder} {line['template']}: stats.hp {actual}, changed.csv {line['new']}")
        if want != int(line["new"]):
            problems.append(f"{folder} {line['template']}: snapshot gives {want}, changed.csv {line['new']}")
        if not ruled:
            problems.append(f"{folder} {line['template']}: no level in the snapshot rules LSB out")

    for (zone, subject), lv in levels.items():
        if (zone, subject) in changed:
            continue
        folder = common.zone_folder(zone)
        if common.zone_exception(folder):
            continue
        try:
            actual = get(folder, subject)
        except Exception as exc:
            if (zone, subject) not in moved:
                problems.append(f"{folder} {subject}: cannot read stats.hp ({exc})")
            continue
        states = {s for r in lv for s in r["states"]}
        if states == {"default"} and actual is not None:
            problems.append(f"{folder} {subject}: stats.hp {actual} where LSB used the formula")
    return problems, len(changed)


if __name__ == "__main__":
    found, count = check()
    print(f"{count} checked, {len(found)} problems")
    for p in found[:50]:
        print(p)
    sys.exit(1 if found else 0)
    sys.exit(1 if found else 0)

"""
Check the respawn change: every changed.csv line's respawn is in the file and equals the
5th-percentile return (never the single soonest; the median when gen.py's RETURN_POINT is
"median") of its snapshot subject, in whole seconds rounded down to 10, is below LSB's,
every spawn of the subject in respawn_spawns is on that one LSB timer, and every gap row
is accounted for once.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT))

from tools.mogsafe.changes.mob_data.common import read_csv  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402


def load(name):
    data = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def check():
    gaps = {r["gap_id"]: r for r in load("respawn_gaps")}
    returns = {(r["zone_id"], r["subject"]): r for r in load("respawn_returns")}
    every = {}
    for s in load("respawn_spawns"):
        every.setdefault((s["zone_id"], s["subject"]), []).append(s)
    point = re.search(r'^RETURN_POINT = "(\w+)" *(?:#|$)', (HERE / "gen.py").read_text(), re.M)[1]
    changed = read_csv(HERE / "changed.csv")
    unchanged = read_csv(HERE / "unchanged.csv")
    problems = []
    seen = sorted({c["gap_id"] for c in changed}) + [u["gap_id"] for u in unchanged]
    if sorted(seen) != sorted(gaps):
        problems.append(f"{len(seen)} rows accounted for, snapshot has {len(gaps)}, or some twice")
    docs = {}
    for line in changed:
        gap = gaps.get(line["gap_id"])
        if gap is None:
            problems.append(f"{line['gap_id']}: not in the snapshot")
            continue
        r = returns[(gap["zone_id"], gap["subject"])]
        rank = max(2, -(-r["kills"] * 5 // 100))
        s = r["soonest"][rank - 1] if rank <= len(r["soonest"]) else r["q05"]
        if point == "median":
            s = r["q50"]
        spawns = every.get((gap["zone_id"], gap["subject"]), [])
        if not spawns or any(x["state"] != "timer" or x["lsb"] != r["lsbs"][0] for x in spawns):
            problems.append(f"{line['gap_id']}: not every spawn of {gap['subject']} is on LSB's {r['lsbs']} timer")
        want = s // 10000 * 10
        mob = int(line["mob"]) if line["mob"].isdigit() else line["mob"]
        path = ROOT / line["file"]
        doc = docs.setdefault(path, MobsYaml.from_file(path))
        actual = doc.get(mob, line["path"].split("."))
        if actual != str(want) or line["new"] != str(want):
            problems.append(f"{line['gap_id']} {mob}: file {actual}, changed.csv {line['new']}, returns give {want}")
        if want >= r["lsbs"][0] or str(r["lsbs"][0]) != line["old"]:
            problems.append(f"{line['gap_id']}: {want} is not sooner than LSB's {r['lsbs']} or old {line['old']} differs")
    return problems, len(changed)


if __name__ == "__main__":
    found, count = check()
    print(f"{count} checked, {len(found)} problems")
    print("\n".join(found))
    sys.exit(1 if found else 0)

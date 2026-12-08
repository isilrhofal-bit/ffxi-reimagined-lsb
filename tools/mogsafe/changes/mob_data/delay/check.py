"""
Check the delay change: every changed.csv line's value is in the file and equals the
retail median of its snapshot row rounded to the nearest 10, and every gap row of the
snapshot is accounted for once, in changed.csv or unchanged.csv.
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.changes.mob_data.common import read_csv  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402


def check():
    snapshot = json.loads((HERE / "snapshots" / "delay_gaps.json").read_text())
    cols = snapshot["columns"]
    rows = {r[cols.index("gap_id")]: dict(zip(cols, r)) for r in snapshot["rows"]}
    changed = read_csv(HERE / "changed.csv")
    unchanged = read_csv(HERE / "unchanged.csv")
    problems = []
    seen = [c["gap_id"] for c in changed] + [u["gap_id"] for u in unchanged]
    if sorted(seen) != sorted(rows):
        problems.append(f"{len(seen)} rows accounted for, snapshot has {len(rows)}, or some twice")
    spawns = {}
    data = json.loads((HERE / "snapshots" / "delay_spawns.json").read_text())
    for r in data["rows"]:
        s = dict(zip(data["columns"], r))
        spawns.setdefault((s["zone_id"], s["subject"]), []).append(s)
    docs = {}
    for line in changed:
        row = rows.get(line["gap_id"])
        if row is None:
            problems.append(f"{line['gap_id']}: not in the snapshot")
            continue
        median = int(re.search(r"median (\d+)", row["retail_says"])[1])
        expected = round(median / 10) * 10 if median % 10 != 5 else median + 5
        lsb = int(re.search(r"^delay (\d+)", row["lsb_says"])[1])
        path = ROOT / line["file"]
        doc = docs.setdefault(path, MobsYaml.from_file(path))
        actual = doc.get(line["mob"], line["path"].split("."))
        if str(expected) != actual or str(expected) != line["new"]:
            problems.append(f"{line['gap_id']}: file {actual}, changed.csv {line['new']}, snapshot median {median} gives {expected}")
        # a dual-wielding mob's interval is not its delay (CBattleEntity::IsDualWielding)
        mine = spawns.get((row["zone_id"], row["subject"]), [])
        if any(s["main_job"] == "nin" and s["family"] == "fomor" for s in mine):
            problems.append(f"{line['gap_id']}: a NIN fomor spawn, which SetupJob makes dual-wield")
        names = [row["subject"]]
        for s in mine:
            try:
                names.append((doc.get(s["spawn_id"], ["script"]) or "").strip("'\""))
            except Exception as exc:
                problems.append(f"{line['gap_id']}: cannot read spawn {s['spawn_id']} ({exc})")
        folder = line["file"].split("/")[2]
        if re.search(r"DUAL_WIELD|dual_wield|DualWield", common.mob_scripts_text(folder, [n for n in names if n])):
            problems.append(f"{line['gap_id']}: its mob script sets dual wield")
        if str(lsb) != line["old"]:
            problems.append(f"{line['gap_id']}: changed.csv old {line['old']}, snapshot LSB {lsb}")
    return problems, len(changed)


if __name__ == "__main__":
    found, count = check()
    print(f"{count} checked, {len(found)} problems")
    print("\n".join(found))
    sys.exit(1 if found else 0)

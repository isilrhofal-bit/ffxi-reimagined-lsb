"""
Check the job trait change: every changed.csv line's mod value is in the file and equals
the value its job_signs counts give, and every gap row is accounted for once.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT))

from tools.mogsafe.changes.mob_data.common import read_csv  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402

MODS = {"double_attack": "double", "triple_attack": "triple", "zanshin": "zanshin", "kick_attack_rate": "kicks"}


def load(name):
    data = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def expected(sign, counts):
    s = counts[sign]
    if sign == "double":
        t = counts.get("triple")
        p_triple = t["n"] / t["of"] if t else 0
        rate = s["n"] / s["of"] / (1 - p_triple)
    elif sign == "zanshin":
        p_hit = s["h"] / s["hof"]
        rate = (s["n"] / s["of"] - p_hit) / (1 - p_hit)
    else:
        rate = s["n"] / s["of"]
    return max(1, min(100, round(rate * 100 + 1e-9)))


def check():
    gaps = {r["gap_id"]: r for r in load("job_gaps")}
    signs = {}
    for r in load("job_signs"):
        signs.setdefault((r["zone_id"], r["subject"]), {})[r["sign"]] = r
    changed = read_csv(HERE / "changed.csv")
    unchanged = read_csv(HERE / "unchanged.csv")
    problems = []
    seen = [c["gap_id"] for c in changed] + [u["gap_id"] for u in unchanged]
    if sorted(seen) != sorted(gaps):
        problems.append(f"{len(seen)} rows accounted for, snapshot has {len(gaps)}, or some twice")
    docs = {}
    for line in changed:
        gap = gaps.get(line["gap_id"])
        if gap is None:
            problems.append(f"{line['gap_id']}: not in the snapshot")
            continue
        mod = line["path"].split(".")[-1]
        want = expected(MODS[mod], signs[(gap["zone_id"], gap["subject"])])
        path = ROOT / line["file"]
        doc = docs.setdefault(path, MobsYaml.from_file(path))
        actual = doc.get(gap["subject"], line["path"].split("."))
        if actual != str(want) or line["new"] != str(want):
            problems.append(f"{line['gap_id']}: file {actual}, changed.csv {line['new']}, counts give {want}")
    return problems, len(changed)


if __name__ == "__main__":
    found, count = check()
    print(f"{count} checked, {len(found)} problems")
    print("\n".join(found))
    sys.exit(1 if found else 0)

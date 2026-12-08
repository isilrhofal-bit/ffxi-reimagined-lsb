"""
Check the immunity change: each template in changed.csv must have, in its mobs.yaml,
exactly its old list plus the bits of its retail_immune rows that pass the threshold,
read from the snapshot's numeric columns (fights, casts) rather than gen.py's parse of
retail_says. Every gap row must be in exactly one of changed.csv and unchanged.csv.
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402

PATH = ["attributes", "resists", "immune_status"]


def names(text):
    text = (text or "").strip()
    if text in ("", "(none)"):
        return []
    return [n.strip() for n in text.strip("[]").split(",") if n.strip()]


def check():
    problems = []
    snap = json.loads((HERE / "snapshots" / "immunity_gaps.json").read_text())
    rows = {r[0]: dict(zip(snap["columns"], r)) for r in snap["rows"]}
    changed = common.read_csv(HERE / "changed.csv")
    unchanged = {r["gap_id"]: r for r in common.read_csv(HERE / "unchanged.csv")}

    seen = set()
    checked = 0
    for line in changed:
        gap_ids = [part.split(":", 1)[0].strip() for part in line["evidence"].split("; immunity/")]
        gap_ids = [g if g.startswith("immunity/") else "immunity/" + g for g in gap_ids]
        bits = set()
        for gap_id in gap_ids:
            row = rows.get(gap_id)
            if row is None:
                problems.append(f"{gap_id}: in changed.csv but not in the snapshot")
                continue
            if gap_id in seen or gap_id in unchanged:
                problems.append(f"{gap_id}: listed twice")
            seen.add(gap_id)
            if row["kind"] != "retail_immune" or row["fights"] < 2 or row["casts"] < 2:
                problems.append(f"{gap_id}: below the threshold but changed")
            if row["subject"] != line["template"]:
                problems.append(f"{gap_id}: subject {row['subject']} is not {line['template']}")
            bits.add(row["item"])
        doc = MobsYaml.from_file(common.ROOT / line["file"])
        actual = names(doc.get(line["template"], PATH))
        old = names(line["old"])
        expected = set(old) | bits
        if set(actual) != expected or len(actual) != len(expected):
            problems.append(f"{line['file']} {line['template']}: has {actual}, expected {sorted(expected)}")
        if names(line["new"]) != actual:
            problems.append(f"{line['file']} {line['template']}: changed.csv says {line['new']}, file has {actual}")
        checked += 1

    for gap_id, row in rows.items():
        if gap_id not in seen and gap_id not in unchanged:
            problems.append(f"{gap_id}: in neither changed.csv nor unchanged.csv")
        if gap_id in unchanged and unchanged[gap_id]["category"] in ("weak",):
            if row["kind"] == "retail_immune" and row["fights"] >= 2 and row["casts"] >= 2:
                problems.append(f"{gap_id}: passes the threshold but listed weak")
    return problems, checked


if __name__ == "__main__":
    found, count = check()
    print(f"{count} checked, {len(found)} problems")
    for p in found:
        print(p)
    sys.exit(1 if found else 0)
    sys.exit(1 if found else 0)

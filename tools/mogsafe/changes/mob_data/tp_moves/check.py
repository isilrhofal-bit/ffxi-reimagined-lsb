"""
Check the TP move changes against the snapshots, without gen.py's code:

- every gap row of tp_gaps is in changed.csv or unchanged.csv, not both;
- every move added (to a shared list or a subject's own list) has a retail_tp_move gap
  row for that subject and list, evidence of >= 3 fights from >= 2 captures (or >= 5
  from one) in subject_moves, and a retail name equal to sql/mob_skills.sql's;
- an added row is in sql/mob_skill_lists.sql;
- a new list's id is in the fork block 60000 to 60999 (FORK.md);
- a repointed template's skill_list_id in mobs.yaml is the new list, and the new list's
  rows are exactly its old list's rows plus the moves of its gap rows.
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT))

from tools.mogsafe.changes.mob_data.common import read_csv, zone_folder  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402


def _norm(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def check():
    change = Change(HERE)
    gaps = {g["gap_id"]: g for g in change.load("tp_gaps").records()}
    evidence = {
        (r["lsb_zone"], r["subject"], r["move"]): r
        for r in change.load("subject_moves").records()
    }
    names = {r["id"]: r["name"] for r in change.load("move_names").records()}
    lists = defaultdict(set)
    for row in SqlFile.from_file(ROOT / "sql" / "mob_skill_lists.sql").rows("mob_skill_lists"):
        lists[row["skill_list_id"]].add(row["mob_skill_id"])
    skills = {
        r["mob_skill_id"]: r["mob_skill_name"]
        for r in SqlFile.from_file(ROOT / "sql" / "mob_skills.sql").rows("mob_skills")
    }
    changed = read_csv(HERE / "changed.csv")
    unchanged = read_csv(HERE / "unchanged.csv")

    problems = []
    checked = 0
    changed_ids = set()
    for line in changed:
        changed_ids.update(line["gap_ids"].split())
    unchanged_ids = {u["gap_id"] for u in unchanged}
    for gap_id in gaps:
        if (gap_id in changed_ids) == (gap_id in unchanged_ids):
            problems.append(f"{gap_id}: in changed {gap_id in changed_ids}, unchanged {gap_id in unchanged_ids}")
    for gap_id in (changed_ids | unchanged_ids) - set(gaps):
        problems.append(f"{gap_id}: listed but not in the snapshot")

    def move_ok(gap_id, list_id):
        gap = gaps.get(gap_id)
        if gap is None or gap["kind"] != "retail_tp_move":
            return f"{gap_id}: not a retail_tp_move row"
        move = int(re.search(r"\((\d+)\)$", gap["item"])[1])
        said = gap["lsb_says"]
        old = 0 if said.startswith("no skill list") else int(re.search(r"(\d+)$", said)[1])
        if list_id is not None and old != list_id:
            return f"{gap_id}: gap row says list {old}, change says {list_id}"
        ev = evidence.get((gap["zone_id"], gap["subject"], move))
        if not ev or ev["fights"] < 3 or (ev["captures"] < 2 and ev["fights"] < 5):
            return f"{gap_id}: evidence below the threshold: {ev and (ev['fights'], ev['captures'])}"
        if _norm(skills.get(move)) != _norm(names.get(move)) or not names.get(move):
            return f"{gap_id}: LSB name {skills.get(move)} is not retail's {names.get(move)}"
        return None

    for line in changed:
        ids = line["gap_ids"].split()
        if line["op"] == "add_row":
            list_id = int(line["target"].split()[1])
            move = int(line["new"])
            checked += 1
            if move not in lists[list_id]:
                problems.append(f"list {list_id}: move {move} missing in the file")
            for gap_id in ids:
                found = move_ok(gap_id, list_id)
                if found:
                    problems.append(found)
                elif int(re.search(r"\((\d+)\)$", gaps[gap_id]["item"])[1]) != move:
                    problems.append(f"{gap_id}: not move {move}")
        elif line["op"] == "repoint":
            checked += 1
            new_id = int(line["new"])
            if not 60000 <= new_id <= 60999:
                problems.append(f"{line['target']}: new list {new_id} is outside the fork block 60000 to 60999")
            folder = line["file"].split("/")[2]
            value = MobsYaml.from_file(ROOT / line["file"]).get(line["target"], ["skill_list_id"])
            if value is None or int(value) != new_id:
                problems.append(f"{line['file']} {line['target']}: skill_list_id {value}, expected {new_id}")
            moves = set()
            old = None
            for gap_id in ids:
                found = move_ok(gap_id, None)
                if found:
                    problems.append(found)
                    continue
                gap = gaps[gap_id]
                if zone_folder(gap["zone_id"]) != folder or gap["subject"] != line["target"]:
                    problems.append(f"{gap_id}: not {folder}/{line['target']}")
                moves.add(int(re.search(r"\((\d+)\)$", gap["item"])[1]))
                said = gap["lsb_says"]
                old = 0 if said.startswith("no skill list") else int(re.search(r"(\d+)$", said)[1])
            expected = (lists[old] if old else set()) | moves
            if lists[new_id] != expected:
                problems.append(
                    f"list {new_id}: rows {sorted(lists[new_id] ^ expected)} differ from list {old} plus {sorted(moves)}"
                )
        elif line["op"] == "new_list":
            if not lists[int(line["target"].split()[1])]:
                problems.append(f"{line['target']}: no rows")
        else:
            problems.append(f"unknown op {line['op']}")
    return problems, checked


if __name__ == "__main__":
    found, count = check()
    print(f"{count} changed values checked, {len(found)} problems")
    for problem in found[:50]:
        print(problem)
    sys.exit(1 if found else 0)
    sys.exit(1 if found else 0)

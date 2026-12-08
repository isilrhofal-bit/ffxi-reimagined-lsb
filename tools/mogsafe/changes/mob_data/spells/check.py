#!/usr/bin/env python3
"""
Check the spell list changes against the snapshots and the tree.

  1. Each changed.csv line holds in the tree: a list row with that range, a removed row
     gone, a template pointing at that list.
  2. Each gap row changed.csv names is closed in the tree and passes its threshold read
     straight from the snapshots: an added spell was finished in >= 3 fights from >= 2
     captures and the subject's list now holds it over the levels retail saw it cast at;
     a removed spell was never cast or begun in >= 50 fights with spells and the subject's
     list no longer holds it.
  3. No exception template (common.py) casts anything other than it did at BASE.

    python3 -I tools/mogsafe/changes/mob_data/spells/check.py
"""

import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.common import MogsafeError  # noqa: E402
from tools.mogsafe.mobs_yaml import MobsYaml  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

ROOT = common.ROOT
BASE = "1d0404aad2"
LISTS = "sql/mob_spell_lists.sql"


def list_rows(text):
    out = defaultdict(dict)
    for row in SqlFile.from_text(text).rows("mob_spell_lists"):
        out[row["spell_list_id"]][row["spell_id"]] = (row["min_level"], row["max_level"])
    return out


def template_lists(text):
    """{template: spell_list_id} of one mobs.yaml text (0 when it names none)."""
    out = {}
    section = None
    current = None
    for line in text.splitlines():
        if re.match(r"^\S", line):
            section = line.rstrip(":").strip()
            continue
        match = re.match(r"^  ([^\s#][^:]*):\s*$", line)
        if match and section == "templates":
            current = match[1].strip("'\"")
            out[current] = 0
            continue
        kv = re.match(r"^    spell_list_id:\s*(\d+)", line)
        if kv and section == "templates" and current:
            out[current] = int(kv[1])
    return out


def check():
    problems = []
    checked = 0
    now_lists = list_rows((ROOT / LISTS).read_text())
    base_text = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE}:{LISTS}"],
                               check=True, capture_output=True, text=True).stdout
    base_lists = list_rows(base_text)

    now_tpl, base_tpl = {}, {}
    for zone_id, folder in common.zone_folders().items():
        path = ROOT / "data" / "zones" / folder / "mobs.yaml"
        if not path.exists():
            continue
        for name, lid in template_lists(path.read_text()).items():
            now_tpl[(zone_id, name)] = lid
        base = subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE}:data/zones/{folder}/mobs.yaml"],
                              capture_output=True, text=True).stdout
        for name, lid in template_lists(base).items():
            base_tpl[(zone_id, name)] = lid

    # 1. changed.csv holds in the tree
    names_by_file = {}
    for row in common.read_csv(HERE / "changed.csv"):
        if row["op"] == "new_list_row" and not 4000 <= int(row["target"].split()[1]) <= 4999:
            problems.append(f"{row['target']}: a new list outside the fork block 4000 to 4999")
    for row in common.read_csv(HERE / "changed.csv"):
        checked += 1
        op = row["op"]
        if op == "spell_list_id":
            folder = row["file"].split("/")[2]
            zone = {f: z for z, f in common.zone_folders().items()}[folder]
            name = row["target"].split(" ", 1)[1]
            if now_tpl.get((zone, name)) != int(row["new"]):
                problems.append(f"{row['file']} {name}: spell_list_id {now_tpl.get((zone, name))}, changed.csv says {row['new']}")
            continue
        list_id = int(row["target"].split()[1])
        new = row["new"].split()
        sid = int(new[0])
        have = now_lists.get(list_id, {}).get(sid)
        if new[2] == "none":
            if have is not None:
                problems.append(f"list {list_id} still holds {sid}")
        else:
            lo, hi = (int(x) for x in new[2].split("~"))
            if have != (lo, hi):
                problems.append(f"list {list_id} spell {sid}: {have}, changed.csv says {(lo, hi)}")

    # 2. each changed gap row, from the snapshots
    change = Change(HERE)
    gaps = {g["gap_id"]: g for g in change.load("spell_gaps").records()}
    ss = {}
    for r in change.load("subject_spells").records():
        ss[(r["zone_id"], r["subject"], r["spell"])] = r
    named = set()
    for line in (HERE / "changed.csv").read_text().splitlines()[1:]:
        named.update(re.findall(r"spell/\d+/[^\s\]]+/\d+", line))
    for gid in sorted(named):
        gap = gaps.get(gid)
        checked += 1
        if gap is None:
            problems.append(f"{gid}: not in the spell_gaps snapshot")
            continue
        zone, subject = gap["zone_id"], gap["subject"]
        sid = int(re.search(r"\((\d+)\)$", gap["item"])[1])
        lid = now_tpl.get((zone, subject))
        held = now_lists.get(lid, {}).get(sid) if lid else None
        if gap["kind"] == "lsb_spell":
            if gap["fights"] < 50 or (zone, subject, sid) in ss:
                problems.append(f"{gid}: removal below the threshold")
            if held is not None:
                problems.append(f"{gid}: list {lid} still holds it at {held}")
            continue
        ev = ss.get((zone, subject, sid))
        if ev is None or ev["finished_fights"] < 3 or ev["captures"] < 2:
            problems.append(f"{gid}: addition below the threshold")
            continue
        if held is None:
            problems.append(f"{gid}: list {lid} lacks spell {sid}")
        elif ev["lo"] is not None and not (held[0] <= ev["lo"] and ev["hi"] <= held[1]):
            problems.append(f"{gid}: list {lid} holds {sid} at {held}, retail cast it at {ev['lo']}~{ev['hi']}")

    # 3. exception templates cast what they did at BASE
    for key, base_lid in base_tpl.items():
        try:
            excepted = common.exception_for(*key)
        except MogsafeError:
            excepted = None
        if not excepted:
            continue
        checked += 1
        now_lid = now_tpl.get(key, 0)
        if base_lists.get(base_lid, {}) != now_lists.get(now_lid, {}):
            problems.append(f"{key}: exception ({excepted[0]}) but its spells changed (list {base_lid} -> {now_lid})")
    return problems, checked


if __name__ == "__main__":
    problems, checked = check()
    for problem in problems:
        print(problem)
    print(f"{checked} checked, {len(problems)} problems")
    sys.exit(1 if problems else 0)
    sys.exit(1 if problems else 0)

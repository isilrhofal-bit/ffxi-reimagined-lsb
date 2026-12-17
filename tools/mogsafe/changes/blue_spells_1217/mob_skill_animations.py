#!/usr/bin/env python3
"""
Writes retail's animation into the sql/mob_skills.sql rows that store it less 2048.

The server packs mob_anim_id unchanged into the 12-bit animation field of the action packet
(src/map/packets/s2c/0x028_battle2.cpp), so a row must hold the value retail sends. Retail
sends animations up to 4095 for TP moves; some rows hold that value less 2048, so the client
plays another animation.

- A row with a capture (snapshots/mob_skill_animations.json, the animation retail sends most
  often for each captured move) whose value is that animation less 2048 gets the retail value.
- A row without a capture gets 2048 added when it belongs to a run of such rows: a row at most
  two ids away, with a value of 2048 or more after this pass, keeps the same distance between id
  and animation once 2048 is added (2983 to 2985 beside 2986, 3631 beside 3632). Rows without
  such a neighbour stay as they are.

    python3 -I tools/mogsafe/changes/blue_spells_1217/mob_skill_animations.py
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.sql_rows import SqlFile  # noqa: E402


def retail_animations():
    data = json.loads((HERE / "snapshots/mob_skill_animations.json").read_text())
    columns = data["columns"]
    return {row[columns.index("skill_id")]: row[columns.index("animation")] for row in data["rows"]}


def corrected(rows, retail):
    """{skill id: new animation} for rows {id: (animation, name)}."""
    fix = {k: a + 2048 for k, (a, _) in rows.items() if retail.get(k) == a + 2048}
    ids = sorted(rows)
    changed = True
    while changed:
        changed = False
        for i, k in enumerate(ids):
            a = rows[k][0]
            if k in fix or k in retail or a >= 2048:
                continue
            neighbours = [ids[j] for j in (i - 1, i + 1) if 0 <= j < len(ids) and abs(ids[j] - k) <= 2]
            in_run = any(
                fix.get(n, rows[n][0]) >= 2048 and n - fix.get(n, rows[n][0]) == k - a - 2048 for n in neighbours
            )
            if in_run:
                fix[k] = a + 2048
                changed = True
    return fix


def main():
    path = REPO / "sql/mob_skills.sql"
    sql = SqlFile.from_file(path)
    rows = {row["mob_skill_id"]: (row["mob_anim_id"], row["mob_skill_name"]) for row in sql.rows("mob_skills")}
    fix = corrected(rows, retail_animations())
    for skill, animation in sorted(fix.items()):
        sql.set(sql.find_one("mob_skills", mob_skill_id=skill), "mob_anim_id", animation)
    sql.save()
    print(f"{len(fix)} rows")


if __name__ == "__main__":
    main()

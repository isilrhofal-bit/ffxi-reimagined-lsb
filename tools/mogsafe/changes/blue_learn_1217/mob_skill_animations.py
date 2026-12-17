#!/usr/bin/env python3
"""
Writes retail's animation into the sql/mob_skills.sql rows whose stored animation differs from
it by something other than 2048 (blue_spells_1217/mob_skill_animations.py fixed those).

snapshots/animations_by_user.json holds, for each such captured move, the animation retail sent
by user. A move retail sends with one animation, whoever uses it, gets that animation. A move
retail sends with each user's own animation (the Meeble Warbles and 3974, 3975) is left as it is:
one row cannot hold it.

    python3 -I tools/mogsafe/changes/blue_learn_1217/mob_skill_animations.py
"""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.sql_rows import SqlFile  # noqa: E402


def main():
    data = json.loads((HERE / "snapshots/animations_by_user.json").read_text())
    columns = data["columns"]
    animations = {}
    for row in data["rows"]:
        record = dict(zip(columns, row))
        animations.setdefault(record["skill_id"], set()).add(record["anim"])

    sql = SqlFile.from_file(REPO / "sql/mob_skills.sql")
    changed = 0
    for skill, values in sorted(animations.items()):
        if len(values) != 1:
            continue
        row = sql.find_one("mob_skills", mob_skill_id=skill)
        (animation,) = values
        if row["mob_anim_id"] != animation:
            sql.set(row, "mob_anim_id", animation)
            changed += 1
    sql.save()
    print(f"{changed} rows")


if __name__ == "__main__":
    main()

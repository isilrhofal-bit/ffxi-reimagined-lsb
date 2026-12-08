#!/usr/bin/env python3
"""
Mob job traits from retail captures: Mogsafe's gaps table, check 'job'.

    python3 -I tools/mogsafe/changes/mob_data/job/gen.py [--refresh]

Mogsafe lists a trait sign retail mobs showed that neither LSB job gives and no LSB mod
or mixin adds. LSB's attack round (attackround.cpp) honours these mods on mobs, each a
percent chance:

  Double Attack  double_attack     tried after Triple Attack fails, per round
  Triple Attack  triple_attack     tried before Double Attack, per round
  Zanshin        zanshin           an extra swing after a missed single first swing
                                   (CBattleEntity, battle_entity.cpp)
  Kick Attacks   kick_attack_rate  only when the main weapon is hand-to-hand

The counts are those of the job_signs snapshot (gap_job's own counting):

  double   n = rounds with exactly two main-hand swings, of = rounds whose first swing hit
  triple   n = rounds with three or more main-hand swings, of = all rounds
  zanshin  n/of = two swings after a missed first swing; h/hof = the same after a hit
  kicks    n = rounds with a kick, of = all rounds

A sign is changed when all of these hold:

  - at least 100 rounds counted (of), shown in at least 5 fights from at least 2 captures;
  - the lower bound of the 95% Wilson interval of n/of is at least 2%;
  - for zanshin, that lower bound is above the upper bound of h/hof's interval;
  - for kicks, the template's weapon skill is hand_to_hand;
  - no exception (common.py), the template exists in the zone's mobs.yaml, and neither
    it, its spawns nor its script use the multi_hit mob mod (which adds swings on its own);
  - the file still holds LSB's value: the template sets no such mod (or already the new
    value), as at the snapshot's LSB load (else file_differs). changed.csv's old is the
    file's value, "none" when unset.

Value, in whole percent, at least 1:

  double   100 * (n/of) / (1 - triple rate), the triple rate being the subject's triple
           n/of (0 when it has none): LSB tries Double Attack only when Triple fails
  triple   100 * n/of
  zanshin  100 * (n/of - h/hof) / (1 - h/hof): the extra swings after a miss beyond those
           Double Attack gives anyway
  kicks    100 * n/of

Two weapons or fists has no matching mod (LSB gives mobs a second hand by job or the
dual_wield mob mod), so those rows are listed and not changed.

Writes changed.csv and unchanged.csv beside this file.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[5]))

from tools.mogsafe.changes.mob_data import common  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

HERE = Path(__file__).resolve().parent
MIN_ROUNDS = 100
MIN_FIGHTS = 5
MIN_CAPTURES = 2
MIN_LOW = 0.02

SIGNS = {
    "Double Attack": ("double", "double_attack"),
    "Triple Attack": ("triple", "triple_attack"),
    "Zanshin": ("zanshin", "zanshin"),
    "Kick Attacks": ("kicks", "kick_attack_rate"),
    "Fists or two weapons": ("two_hands", None),
}
MULTI_HIT = re.compile(r"multi_hit|MultiHit|MULTI_HIT")


def block_text(doc, mob, section):
    start = doc._mob_line(mob, section)
    return "\n".join(doc.lines[start : doc._block_last(start) + 1])


def spawns_of(doc, subject):
    doc._mob_line(subject, "templates")  # raises when missing
    top, _ = doc._children(-1)
    if "spawns" not in top:
        return []
    spawns, _ = doc._children(top["spawns"])
    return [
        int(s) for s in spawns
        if (doc.get(int(s), ["template"]) or "").strip("'\"") == subject
    ]


def script_text(folder, doc, subject, spawns):
    """The text of the template's and its spawns' mob scripts (common.mob_script)."""
    names = {subject} | {
        (doc.get(s, ["script"]) or "").strip("'\"") for s in spawns
    }
    return common.mob_scripts_text(folder, [n for n in names if n])


def value_for(sign, s, signs):
    """The mod value in whole percent, from the sign's counts."""
    rate = s["n"] / s["of"]
    if sign == "double":
        t = signs.get("triple")
        triple = t["n"] / t["of"] if t and t["of"] else 0.0
        rate = rate / (1 - triple)
    elif sign == "zanshin":
        hit = s["h"] / s["hof"]
        rate = (rate - hit) / (1 - hit)
    return max(1, min(100, int(rate * 100 + 0.5)))


def plan():
    change = Change(HERE)
    rows = change.load("job_gaps").records()
    signs = {}
    for s in change.load("job_signs").records():
        signs.setdefault((s["zone_id"], s["subject"]), {})[s["sign"]] = s
    changes, unchanged = [], []
    for row in rows:
        gap = row["gap_id"]
        if row["kind"] != "retail_job":
            unchanged.append((gap, row["kind"], row["lsb_says"]))
            continue
        label = row["item"].split(" (")[0]
        sign, mod = SIGNS[label]
        if mod is None:
            unchanged.append((gap, "no_mod", f"{row['retail_says']}: LSB has no mod for a second hand or fists"))
            continue
        found = common.exception_for(row["zone_id"], row["subject"])
        if found:
            unchanged.append((gap, found[0], found[1]))
            continue
        subject_signs = signs.get((row["zone_id"], row["subject"]), {})
        s = subject_signs.get(sign)
        if s is None:
            unchanged.append((gap, "weak", "no counts in job_signs"))
            continue
        low, high = common.wilson(s["n"], s["of"])
        counts = f"{s['n']} of {s['of']}, in {s['showed']} fights from {s['captures_showed']} captures, 95% {low:.3f} to {high:.3f}"
        if s["of"] < MIN_ROUNDS or s["showed"] < MIN_FIGHTS or s["captures_showed"] < MIN_CAPTURES or low < MIN_LOW:
            unchanged.append((gap, "weak", counts))
            continue
        if sign == "zanshin":
            hit_high = common.wilson(s["h"], s["hof"])[1]
            if s["hof"] == 0 or low <= hit_high:
                unchanged.append((gap, "weak", f"{counts}; after a hit {s['h']} of {s['hof']}"))
                continue
            counts += f"; after a hit {s['h']} of {s['hof']}"
        folder = common.zone_folder(row["zone_id"])
        doc = common.mobs_yaml(folder)
        try:
            spawns = spawns_of(doc, row["subject"])
        except Exception:
            unchanged.append((gap, "moved", f"no template {row['subject']} in {folder}/mobs.yaml"))
            continue
        if sign == "kicks":
            skill = doc.get(row["subject"], ["attributes", "combat", "skill"])
            if skill != "hand_to_hand":
                unchanged.append((gap, "no_mod", f"{counts}; weapon skill {skill}: LSB kicks only with hand-to-hand"))
                continue
        text = block_text(doc, row["subject"], "templates")
        text += "".join(block_text(doc, sp, "spawns") for sp in spawns)
        text += script_text(folder, doc, row["subject"], spawns)
        if MULTI_HIT.search(text):
            unchanged.append((gap, "multi_hit", "multi_hit mob mod in its template, spawns or script"))
            continue
        if any(doc.get(sp, ["attributes", "mods", mod]) is not None for sp in spawns):
            unchanged.append((gap, "spawn_override", f"a spawn sets its own {mod}"))
            continue
        held = doc.get(row["subject"], ["attributes", "mods", mod])
        new = value_for(sign, s, subject_signs)
        if held is not None and held != str(new):
            unchanged.append((gap, "file_differs", f"the template already sets {mod} {held}, which LSB's load did not show"))
            continue
        if sign == "double" and "triple" in subject_signs:
            t = subject_signs["triple"]
            counts += f"; triple {t['n']} of {t['of']}"
        changes.append(
            {
                "gap_id": gap,
                "file": f"data/zones/{folder}/mobs.yaml",
                "folder": folder,
                "mob": row["subject"],
                "path": ["attributes", "mods", mod],
                "old": "none" if held is None or held == str(new) else held,
                "new": new,
                "evidence": f"{label}: {counts}",
            }
        )
    return changes, unchanged


def main(argv):
    if "--refresh" in argv:
        print(Change(HERE).refresh_plan(), end="")
        return 0
    changes, unchanged = plan()
    written = []
    for change in changes:
        doc = common.mobs_yaml(change["folder"])
        doc.set(change["mob"], change["path"], change["new"])
        written.append(
            (change["file"], change["mob"], ".".join(change["path"]), change["old"],
             change["new"], change["gap_id"], change["evidence"])
        )
    common.save_all()
    common.write_csv(HERE / "changed.csv", ["file", "mob", "path", "old", "new", "gap_id", "evidence"], written)
    common.write_csv(HERE / "unchanged.csv", ["gap_id", "category", "reason"], sorted(unchanged))
    print(f"job: {len(changes)} changed, {len(unchanged)} unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

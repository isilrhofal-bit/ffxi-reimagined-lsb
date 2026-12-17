#!/usr/bin/env python3
"""
Retail minigame values (0x115) against LSB's fishing formulas and rows, from the snapshots in
snapshots/. No database: sql/fishing_*.sql are parsed.

    python3 -I tools/mogsafe/changes/fishing_data_1217/fishing_data.py tables   # writes comparison.md
    python3 -I tools/mogsafe/changes/fishing_data_1217/fishing_data.py apply    # writes the settled values into sql/fishing_fish.sql

The retail rules, each fitting every cast it can be checked on (test_fishing_data.py):

- arrow_damage = floor(difficulty * (fish_attack + lgd_bonus_attack if legendary) / 100) * 20
- arrow_regen  = floor(arrow_damage / 20 * recovery / 100) * (7 with a keen angler's sense, else 10),
                 recovery = lgd_recovery on a legendary catch, else fish_recovery
- arrow_delay  = min(15, floor((base_delay + rod bonus for the size) * (9 + count) / 10) + 2 with an active Penguin Ring)
- move         = the same with base_move
- stamina      = multiplier (95..105) * floor(((skill_level + 36) / 2) * (9 + count) / 10)

angler_sense 0 and 2 are a small catch, 1 and 3 a large one; 2 and 3 are the keen sense.
"""

import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

# The commit this change starts from: "before" in the tables
BASE = "67de817482"
GOLDFISH_BASKET = 17013  # a different minigame
PENGUIN_RING = 2
CAP = 15
TINY_GOLDFISH = 4310  # Goldfish Basket only, stamina 0


def sql(name, text=None):
    path = REPO / "sql" / f"{name}.sql"
    return SqlFile.from_text(text, str(path)) if text is not None else SqlFile.from_file(path)


def base_sql(name):
    text = subprocess.run(["git", "-C", str(REPO), "show", f"{BASE}:sql/{name}.sql"], check=True, capture_output=True, text=True).stdout
    return sql(name, text)


def scaled(value, count):
    return value * (9 + count) // 10


def arrow_damage(difficulty, attack):
    return difficulty * attack // 100 * 20


def arrow_heal(damage, recovery, keen):
    return damage // 20 * recovery // 100 * (7 if keen else 10)


def delay_move(base_delay, base_move, large, rod, count, penguin):
    bonus = PENGUIN_RING if penguin else 0
    d = scaled(base_delay + (rod["lg_delay_bonus"] if large else rod["sm_delay_bonus"]), count) + bonus
    m = scaled(base_move + (rod["lg_move_bonus"] if large else rod["sm_move_bonus"]), count) + bonus
    return min(CAP, d), min(CAP, m)


def staminas(skill, count):
    half = scaled((skill + 36) // 2, count)
    return {m * half for m in range(95, 106)}


def hooked_counts(sensed_only, n_caught, max_hook):
    """
    How many fish may have been on the hook. Unknown when only a keen sense named the fish. When
    some were caught, at least that many: two Yellow Globe catches of one fish carry the delay and
    stamina of two (https://lens.sruon.dev/c/zkGw0duja_3C#packet=14354 and #packet=14595).
    """
    if sensed_only:
        return range(1, max(1, max_hook) + 1)
    return range(n_caught, max(n_caught, max_hook) + 1)


def keen(row):
    return row["angler_sense"] in (2, 3)


def large(row):
    return row["angler_sense"] in (1, 3)


class Data:
    def __init__(self, fish_sql=None, rod_sql=None):
        change = Change(HERE)
        self.minigames = change.load("minigames").records()
        self.staminas = change.load("staminas").records()
        self.fish_sql = fish_sql or sql("fishing_fish")
        self.rod_sql = rod_sql or sql("fishing_rod")
        self.fish = {r["fishid"]: r for r in self.fish_sql.rows("fishing_fish")}
        self.rods = {r["rodid"]: r for r in self.rod_sql.rows("fishing_rod")}
        self.mobs = {r["mobid"]: r for r in sql("fishing_mob").rows("fishing_mob")}

    def rows_with_rod(self):
        return [r for r in self.minigames if r["rod_id"] in self.rods and r["rod_id"] != GOLDFISH_BASKET]

    def catch_of(self, row):
        """('fish', id) for a fish or item, ('mob', id) for a monster, None when not known."""
        if row["hook"] == "monster":
            return ("mob", row["monster_id"]) if row["monster_id"] else None
        fid = row["item_id"] or row["sensed_id"]
        return ("fish", fid) if fid else None

    def by_catch(self):
        out = defaultdict(list)
        for row in self.rows_with_rod():
            key = self.catch_of(row)
            if key:
                out[key].append(row)
        return out

    def counts(self, row, max_hook):
        return hooked_counts(row["item_id"] is None and row["hook"] != "monster", row["n_caught"], max_hook)

    # --- the rules, per catch row ---

    def recovery(self, rod, legendary):
        return rod["lgd_recovery"] if legendary else rod["fish_recovery"]

    def attack(self, rod, legendary):
        return rod["fish_attack"] + (rod["lgd_bonus_attack"] if legendary else 0)

    def heal_fits(self, row, legendary):
        rod = self.rods[row["rod_id"]]
        return arrow_heal(row["arrow_damage"], self.recovery(rod, legendary), keen(row)) == row["arrow_regen"]

    def difficulties(self, rows, legendary):
        out = None
        for row in rows:
            attack = self.attack(self.rods[row["rod_id"]], legendary)
            fits = {d for d in range(256) if arrow_damage(d, attack) == row["arrow_damage"]}
            out = fits if out is None else out & fits
        return out or set()

    def delay_move_pairs(self, rows, max_hook):
        """Every (base_delay, base_move) that gives every cast its delay and move."""

        def fits(row, bd, bm):
            rod = self.rods[row["rod_id"]]
            seen = (row["arrow_delay"], row["move_frequency"])
            for count in self.counts(row, max_hook):
                if seen == delay_move(bd, bm, large(row), rod, count, False):
                    return True
                # The ring's effect shows only on casts with a Penguin Ring equipped (or gear unknown)
                if row["penguin"] != 0 and seen == delay_move(bd, bm, large(row), rod, count, True):
                    return True
            return False

        return {(bd, bm) for bd in range(16) for bm in range(16) if all(fits(r, bd, bm) for r in rows)}

    def skills(self, fish_id, max_hook):
        rows = [r for r in self.staminas if r["fish_id"] == fish_id]
        out = set(range(256))
        for row in rows:
            counts = hooked_counts(row["sensed_only"], row["n_caught"], max_hook)
            out &= {s for s in range(256) if any(row["stamina"] in staminas(s, c) for c in counts)}
        return out, rows


def nearest(values, current):
    return min(values, key=lambda v: (abs(v - current), v))


def nearest_pair(pairs, current):
    return min(pairs, key=lambda p: (abs(p[0] - current[0]) + abs(p[1] - current[1]), p))


def settle(data, key, rows):
    """What retail's casts settle for one fishing_fish row, and LSB's values."""
    fish = data.fish[key[1]]
    out = {"id": key[1], "name": fish["name"], "casts": sum(r["casts"] for r in rows), "lens_url": min(r["lens_url"] for r in rows)}

    # Legendary: the heal tells it on a rod whose lgd_recovery differs from fish_recovery
    telling = [r for r in rows if data.rods[r["rod_id"]]["lgd_recovery"] != data.rods[r["rod_id"]]["fish_recovery"]]
    legendary = bool(fish["legendary"])
    if telling:
        normal = all(data.heal_fits(r, False) for r in telling) and data.difficulties(rows, False)
        legend = all(data.heal_fits(r, True) for r in telling) and data.difficulties(rows, True)
        if bool(normal) != bool(legend):
            out["legendary"] = 1 if legend else 0
            legendary = bool(legend)

    diffs = data.difficulties(rows, legendary)
    if diffs:
        out["difficulty"] = fish["difficulty"] if fish["difficulty"] in diffs else nearest(diffs, fish["difficulty"])
        out["difficulty_set"] = sorted(diffs)

    sizes = {large(r) for r in rows}
    if len(sizes) == 1:
        out["size_type"] = 1 if sizes.pop() else 0

    pairs = data.delay_move_pairs(rows, fish["max_hook"])
    if pairs:
        current = (fish["base_delay"], fish["base_move"])
        out["delay_move"] = current if current in pairs else nearest_pair(pairs, current)
        out["delay_set"] = sorted({p[0] for p in pairs})
        out["move_set"] = sorted({p[1] for p in pairs})
    return out


def settle_skill(data, fish_id):
    fish = data.fish[fish_id]
    skills, rows = data.skills(fish_id, fish["max_hook"])
    if not rows:
        return None
    return {
        "skill_level": fish["skill_level"] if fish["skill_level"] in skills else (nearest(skills, fish["skill_level"]) if skills else None),
        "skill_set": sorted(skills),
        "casts": sum(r["casts"] for r in rows),
        "lens_url": min(r["lens_url"] for r in rows),
    }


def changes(data):
    """{fishid: {column: (before, after)}} for every fishing_fish value retail's casts settle otherwise."""
    out = defaultdict(dict)
    for key, rows in sorted(data.by_catch().items()):
        if key[0] != "fish" or key[1] not in data.fish:
            continue
        fish = data.fish[key[1]]
        s = settle(data, key, rows)
        for column in ("legendary", "difficulty", "size_type"):
            if column in s and s[column] != fish[column]:
                out[key[1]][column] = (fish[column], s[column])
        if "delay_move" in s:
            for column, value in zip(("base_delay", "base_move"), s["delay_move"]):
                if value != fish[column]:
                    out[key[1]][column] = (fish[column], value)
    return out


def skill_changes(data):
    out = {}
    for fish_id in sorted({r["fish_id"] for r in data.staminas}):
        if fish_id not in data.fish or fish_id == TINY_GOLDFISH:
            continue
        s = settle_skill(data, fish_id)
        if s and s["skill_level"] is not None and s["skill_level"] != data.fish[fish_id]["skill_level"]:
            out[fish_id] = (data.fish[fish_id]["skill_level"], s["skill_level"])
    return out


def apply():
    """Settle legendary and size first: difficulty, delay and move depend on them."""
    for _ in range(3):
        data = Data()
        todo = changes(data)
        for fish_id, (before, after) in skill_changes(data).items():
            todo[fish_id]["skill_level"] = (before, after)
        if not todo:
            return
        for fish_id, columns in todo.items():
            row = data.fish_sql.find_one("fishing_fish", fishid=fish_id)
            for column, (_, after) in columns.items():
                data.fish_sql.set(row, column, after)
        data.fish_sql.save()
    raise SystemExit("the settled values do not converge")


def fmt(values):
    if not values:
        return "none"
    if len(values) > 2 and values == list(range(values[0], values[-1] + 1)):
        return f"{values[0]}-{values[-1]}"
    return ", ".join(str(v) for v in values)


def tables():
    before = Data(fish_sql=base_sql("fishing_fish"), rod_sql=base_sql("fishing_rod"))
    after = Data()
    lines = ["# Fishing data against retail, 2026-12-17", "",
             f"Written by fishing_data.py tables from snapshots/ ({len(after.minigames)} minigame groups, {len(after.staminas)} stamina groups).",
             f"Before is LSB {BASE}; after is this change. Each row names the first cast (lens_url) of the catch.", ""]

    # 1. arrow_regen
    lines += ["## 1. arrow_regen (what a wrong arrow heals)", "",
              "Groups of casts by rule; a group fits when the formula gives the value retail sent.", "",
              "| catch | rule | casts | fit before | fit after |", "|---|---|---|---|---|"]
    tally = Counter()
    for row in after.rows_with_rod():
        key = after.catch_of(row)
        kind = "monster" if row["hook"] == "monster" else ("unknown fish" if key is None or key[1] not in after.fish else "fish or item")
        rule = "keen sense (x7)" if keen(row) else "x10"
        for label, d in (("before", before), ("after", after)):
            rod = d.rods[row["rod_id"]]
            has_lgd = "lgd_recovery" in rod.columns
            if key and key[0] == "fish" and key[1] in d.fish:
                legendary = bool(d.fish[key[1]]["legendary"])
                options = {rod["lgd_recovery"] if (legendary and has_lgd) else rod["fish_recovery"]}
            else:
                options = {rod["fish_recovery"]} | ({rod["lgd_recovery"]} if has_lgd else set())
            ok = any(arrow_heal(row["arrow_damage"], rc, keen(row)) == row["arrow_regen"] for rc in options)
            tally[(kind, rule, label, ok)] += row["casts"]
        tally[(kind, rule, "casts")] += row["casts"]
    for kind in ("fish or item", "unknown fish", "monster"):
        for rule in ("x10", "keen sense (x7)"):
            n = tally[(kind, rule, "casts")]
            if n:
                lines.append(f"| {kind} | {rule} | {n} | {tally[(kind, rule, 'before', True)]} | {tally[(kind, rule, 'after', True)]} |")
    lines += ["", "Before counts LSB's keen-sense 0.7 (fishingutils.cpp FishingCheck), which already gave x7: the 0.7 groups of the bug row are all keen-sense casts.",
              "An unknown fish fits when one of the rod's two recoveries gives the value.", "",
              "Recovery per rod, from every legendary and non-legendary catch with a known fish:", "",
              "| rod | fish_recovery | lgd_recovery (after) | legendary casts | first cast |", "|---|---|---|---|---|"]
    for rod_id, rod in sorted(after.rods.items()):
        casts = [r for r in after.rows_with_rod() if r["rod_id"] == rod_id and after.catch_of(r) and after.catch_of(r)[0] == "fish"
                 and after.catch_of(r)[1] in after.fish and after.fish[after.catch_of(r)[1]]["legendary"]]
        if rod["lgd_recovery"] != rod["fish_recovery"]:
            lines.append(f"| {rod_id} {rod['name']} | {rod['fish_recovery']} | {rod['lgd_recovery']} | {sum(r['casts'] for r in casts)} | {min((r['lens_url'] for r in casts), default='no retail cast')} |")

    # 2. difficulty, delay, move, size, legendary
    lines += ["", "## 2. fishing_fish rows: legendary, difficulty, size, base_delay, base_move", "",
              "Every fishing_fish row with a retail cast. Retail columns are the values that fit every cast (a range where the cap of 15 hides the exact value).", "",
              "| fish | casts | legendary | difficulty LSB / retail | size LSB / retail | delay LSB / retail | move LSB / retail | after | first cast |",
              "|---|---|---|---|---|---|---|---|---|"]
    for key, rows in sorted(before.by_catch().items()):
        if key[0] != "fish":
            continue
        if key[1] not in before.fish:
            lines.append(f"| {key[1]} (not in fishing_fish) | {sum(r['casts'] for r in rows)} | | | | | | | {min(r['lens_url'] for r in rows)} |")
            continue
        fish_b = before.fish[key[1]]
        s = settle(after, key, after.by_catch()[key]) if key in after.by_catch() else {}
        fish_a = after.fish[key[1]]
        sb = {0: "small", 1: "large"}
        retail_size = sb.get(s.get("size_type"), "both")
        cols = [
            f"{fish_b['legendary']} -> {fish_a['legendary']}" if fish_b["legendary"] != fish_a["legendary"] else str(fish_a["legendary"]),
            f"{fish_b['difficulty']} / {fmt(s.get('difficulty_set', []))}",
            f"{sb[fish_b['size_type']]} / {retail_size}",
            f"{fish_b['base_delay']} / {fmt(s.get('delay_set', []))}",
            f"{fish_b['base_move']} / {fmt(s.get('move_set', []))}",
        ]
        changed = [c for c in ("legendary", "difficulty", "size_type", "base_delay", "base_move") if fish_b[c] != fish_a[c]]
        after_text = ", ".join(f"{c} {fish_a[c]}" for c in changed) or "same"
        lines.append(f"| {key[1]} {fish_b['name']} | {s.get('casts', sum(r['casts'] for r in rows))} | " + " | ".join(cols) + f" | {after_text} | {min(r['lens_url'] for r in rows)} |")

    lines += ["", "Monsters (fishing_mob): retail values per monster entity, not changed (see the end of this file).", "",
              "| mob | name | casts | difficulty LSB / retail | delay LSB / retail | move LSB / retail | first cast |", "|---|---|---|---|---|---|---|"]
    for key, rows in sorted(after.by_catch().items()):
        if key[0] != "mob":
            continue
        mob = after.mobs.get(key[1])
        if mob is None:
            lines.append(f"| {key[1]} | not in fishing_mob | {sum(r['casts'] for r in rows)} | | | | {min(r['lens_url'] for r in rows)} |")
            continue
        diffs = after.difficulties(rows, False)
        pairs = after.delay_move_pairs([dict(r, angler_sense=1) for r in rows], 1)
        lines.append(f"| {key[1]} | {mob['name']} | {sum(r['casts'] for r in rows)} | {mob['difficulty']} / {fmt(sorted(diffs))} | {mob['base_delay']} / {fmt(sorted({p[0] for p in pairs}))} | {mob['base_move']} / {fmt(sorted({p[1] for p in pairs}))} | {min(r['lens_url'] for r in rows)} |")

    # 3. skill and stamina
    lines += ["", "## 3. skill_level against stamina", "",
              "Every fish whose skill_level fit no retail stamina before, and multi-fish catches.", "",
              "| fish | casts | skill before / retail | after | first cast |", "|---|---|---|---|---|"]
    for fish_id in sorted({r["fish_id"] for r in after.staminas}):
        if fish_id not in before.fish or fish_id == TINY_GOLDFISH:
            continue
        s_b = settle_skill(before, fish_id)
        s_a = settle_skill(after, fish_id)
        if before.fish[fish_id]["skill_level"] not in s_b["skill_set"] or before.fish[fish_id]["skill_level"] != after.fish[fish_id]["skill_level"]:
            lines.append(f"| {fish_id} {before.fish[fish_id]['name']} | {s_a['casts']} | {before.fish[fish_id]['skill_level']} / {fmt(s_a['skill_set'])} | {after.fish[fish_id]['skill_level']} | {s_a['lens_url']} |")
    lines += ["", "Multi-fish catches (stamina half by number caught, retail):", "", "| fish | skill | 1 | 2 | 3 | first cast |", "|---|---|---|---|---|---|"]
    for fish_id in sorted({r["fish_id"] for r in after.staminas if r["n_caught"] > 1 and not r["sensed_only"]}):
        f = after.fish[fish_id]
        halves = {}
        for n in (1, 2, 3):
            rows = [r for r in after.staminas if r["fish_id"] == fish_id and r["n_caught"] == n and not r["sensed_only"]]
            found = sorted({h for r in rows for h in range(1, 200) if r["stamina"] % h == 0 and 95 <= r["stamina"] // h <= 105 and h == scaled((f['skill_level'] + 36) // 2, n)})
            halves[n] = f"{fmt(found)} ({sum(r['casts'] for r in rows)} casts)" if rows else "-"
        first = min(r["lens_url"] for r in after.staminas if r["fish_id"] == fish_id and r["n_caught"] > 1)
        lines.append(f"| {fish_id} {f['name']} | {f['skill_level']} | {halves[1]} | {halves[2]} | {halves[3]} | {first} |")
    (HERE / "comparison.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    {"tables": tables, "apply": apply}[sys.argv[1]]()

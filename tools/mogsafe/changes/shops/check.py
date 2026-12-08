"""
Checks the shop scripts against the snapshots, without a database:

    python3 -I tools/mogsafe/changes/shops/check.py

For every shop this change edited, it reads the stock from the Lua script as it now stands
and recomputes each price retail showed: the base at the opening's price rank for a fame shop,
the base itself otherwise. Exits 1 on any mismatch.
"""

import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence as ev  # noqa: E402
import shops  # noqa: E402
from evidence import REPO  # noqa: E402

failures = []


def fail(msg):
    failures.append(msg)
    print(f"FAIL {msg}")


def check_fame():
    """Each fame shop: its call names the area, and at the rank an LSB shop of that area showed the
    same character within the window, the script's bases give retail's prices."""
    for name, path, zone, ids, area in shops.FAME:
        text = (REPO / path).read_text()
        if f"xi.shop.general(player, stock, xi.fameArea.{area})" not in text:
            fail(f"{name}: shop call without xi.fameArea.{area}")
            continue
        bases = {item: price for _, item, price, _ in ev.stock_rows(REPO / path)}
        before = len(failures)
        checked = 0
        for o in ev.npc_openings({zone}, ids, set(bases)):
            ref = ev.references_near(o).get(area)
            if ref is None or abs(ref[2]) > shops.FAME_MATCH_HOURS:
                continue
            checked += 1
            for item, price in o["items"]:
                if item in bases and ev.price_at(bases[item], ref[0]) != price and item not in STOCK_PENDING.get(name, ()):
                    fail(f"{name} {o['capture_id']}: item {item} shows {ev.price_at(bases[item], ref[0])} at rank {ref[0]}, retail {price}")
        if checked == 0 and name not in shops.FAME_UNCONFIRMED:
            fail(f"{name}: no opening with a {area} reference")
        if name in shops.FAME_UNCONFIRMED:
            # No reference to price it by; check_stock prices it at its solved ranks.
            print(f"ok   {name}: xi.fameArea.{area}, no reference of that area near its openings")
            continue
        if len(failures) == before:
            print(f"ok   {name}: {checked} openings priced at the {area} rank of the same character")


# Items whose LSB base is corrected by the stock part, not the fame part. Empty once it is applied.
STOCK_PENDING = {}


def check_stock():
    """Every stock this change edited: each item's newest retail price, recomputed from the script."""
    for spec in shops.STOCK:
        rows = ev.stock_rows(REPO / spec["file"], spec.get("start"), spec.get("end"))
        bases = {item: price for _, item, price, _ in rows}
        enum = ev.item_enum()
        for name, _ in spec.get("add", []):
            if enum.get(name) not in bases:
                fail(f"{spec['name']}: {name} not in its stock")
        ops = ev.npc_openings(spec["zones"], spec["ids"], set(bases), spec.get("min_overlap", 0.6))
        if spec["method"] == "latest":
            ranks = [None] * len(ops)
        elif spec["method"] == "joint":
            ranks = shops.opening_ranks(spec, ops, bases)
        else:
            # The rank the script's own bases give each opening.
            ranks = [ev.opening_rank(o["items"], bases) for o in ops]
        newest = {}
        agree = total = 0
        for o, rank in zip(ops, ranks):
            if spec["method"] != "latest" and rank is None:
                continue
            for item, price in o["items"]:
                if item not in bases:
                    continue
                shown = bases[item] if rank is None else ev.price_at(bases[item], rank)
                total += 1
                agree += shown == price
                newest[item] = (o["ts_ms"], shown, price, o["capture_id"])
        before = len(failures)
        for item, (ts, shown, price, cap) in sorted(newest.items()):
            if shown != price:
                fail(f"{spec['name']}: item {item} would show {shown} in {cap}, retail {price}")
        if len(failures) == before:
            print(f"ok   {spec['name']}: newest price of {len(newest)} items matches; {agree} of {total} item prices in {len(ops)} openings")


def check_carbonara():
    """Carbonara (5190) shows in a foodstuffs opening exactly when Rhapsody in Fuchsia items do."""
    rows = ev.stock_rows(REPO / "scripts/globals/shop.lua", r"^    \[xi\.shop\.curio\.foodStuffs\] =", r"^    },")
    lines = (REPO / "scripts/globals/shop.lua").read_text().split("\n")
    fuchsia = {item for idx, item, _, _ in rows if "RHAPSODY_IN_FUCHSIA" in lines[idx]}
    food = {item for _, item, _, _ in rows}
    if 5190 not in fuchsia:
        fail("Curio Vendor Moogle: Carbonara (5190) not a Rhapsody in Fuchsia foodstuff")
    spec = next(s for s in shops.STOCK if s["name"] == "Curio Vendor Moogle")
    n = 0
    for o in ev.npc_openings(spec["zones"], spec["ids"], food, spec["min_overlap"]):
        items = {i for i, _ in o["items"]}
        n += 1
        if 5706 in items:
            fail(f"Curio Vendor Moogle: Homemade Carbonara in {o['capture_id']}")
        if (5190 in items) != bool((items & fuchsia) - {5190}):
            fail(f"Curio Vendor Moogle: Carbonara and Fuchsia items disagree in {o['capture_id']}")
    print(f"ok   Curio Vendor Moogle: Carbonara follows Rhapsody in Fuchsia in {n} foodstuff openings")


def check_quesse_dart():
    rows = ev.stock_rows(REPO / "scripts/zones/Windurst_Woods/npcs/Quesse.lua")
    line = next(ln for _, item, _, ln in rows if item == 17307)
    if not line.rstrip().endswith(", 3 },"):
        fail(f"Quesse: Dart not at place 3: {line.strip()}")
    spec = next(s for s in shops.STOCK if s["name"] == "Quesse")
    ops = ev.npc_openings(spec["zones"], spec["ids"], {item for _, item, _, _ in rows})
    rank3 = [o for o in ops if o["conquest_rank"] == 3]
    missing = [o["capture_id"] for o in ops if 17307 not in dict(o["items"])]
    if missing or not rank3:
        fail(f"Quesse: Dart missing from {missing}, {len(rank3)} openings at conquest rank 3")
    else:
        print(f"ok   Quesse: Dart in all {len(ops)} openings, {len(rank3)} at conquest rank 3")


def check_chomo_ranks():
    """Every Chomo Jinjahl item needs the guild rank retail sends with it."""
    path = REPO / "scripts/globals/shop.lua"
    lines = path.read_text().split("\n")
    rows = ev.stock_rows(path, r"^    \[xi\.skill\.COOKING\] =", r"^    },")
    want = shops.chomo_ranks()
    before = len(failures)
    for idx, item, _, _ in rows:
        have = re.search(r"xi\.craftRank\.([A-Z]+)", lines[idx]).group(1)
        if item in want and want[item] != have:
            fail(f"Chomo Jinjahl: item {item} needs {have} in LSB, {want[item]} in retail")
    if len(failures) == before:
        print(f"ok   Chomo Jinjahl: guild ranks of {len(rows)} items match retail's GuildInfo")


def check_shinogi():
    text = (REPO / "scripts/data/guild_shops.lua").read_text()
    base = int(re.search(r"VALUES \(16913,.*,(\d+)\);", (REPO / "sql/item_basic.sql").read_text()).group(1))
    before = len(failures)
    for guild in shops.SHINOGI:
        block = text[text.index(f"    ['{guild}'] ="):]
        block = block[:block.index("\n    },")]
        m = re.search(r"^\s+\{ id = xi\.item\.SHINOGI,.*targetStock = (\d+),", block, re.M)
        if not m or int(m.group(1)) != 0:
            fail(f"{guild}: no Shinogi row with targetStock 0")
    for r in ev.records("guild_shinogi"):
        # LSB's guild sell price at stock 0 is 1.5 times the base (scripts/globals/guild_shops.lua).
        if r["kind"] != "guild_buys" or r["stock"] != 0 or r["price"] != base * 3 // 2:
            fail(f"Shinogi: retail row {r} is not bought at 1.5 times {base} with none in stock")
    if len(failures) == before:
        print(f"ok   Shinogi: bought at {base * 3 // 2} by {len(shops.SHINOGI)} guilds, never stocked")


def check_enum():
    sql = (REPO / "sql/item_basic.sql").read_text()
    enum = ev.item_enum()
    before = len(failures)
    for name, item in shops.ENUM_FIXES + shops.NPC_ENUM:
        long_name = re.search(rf"VALUES \({item},\d+,'([a-z0-9_]+)'", sql).group(1)
        if enum.get(name) != item or long_name.upper() != name:
            fail(f"enum {name} = {enum.get(name)}, item_basic {item} is {long_name}")
    if len(failures) == before:
        print(f"ok   enum: {len(shops.ENUM_FIXES) + len(shops.NPC_ENUM)} entries match sql/item_basic.sql")


def check_new_shops():
    """Each new shop's script lists exactly the items, at exactly the prices, of its openings."""
    for spec in shops.NEW_SHOPS:
        ops, prices = shops.new_shop_evidence(spec)
        path = REPO / spec["script"]
        if not path.exists():
            fail(f"{spec['name']}: no script")
            continue
        have = [(item, price) for _, item, price, _ in ev.stock_rows(path)]
        want = [(ev.item_enum()[n], prices[ev.item_enum()[n]]) for n in spec["items"]]
        if have != want:
            fail(f"{spec['name']}: stock {have}, retail {want}")
        elif "xi.shop.general(player, stock)" not in path.read_text():
            fail(f"{spec['name']}: no shop call")
        else:
            print(f"ok   {spec['name']}: {len(have)} items as in {len(ops)} openings")


def check_constant_ratio():
    """No shop priced as without fame shows all items at one ratio in an opening (fame pricing),
    and the check does find it in Solby-Maholby, which LSB had priced without fame."""
    before = len(failures)
    enum = ev.item_enum()
    for spec in shops.STOCK:
        rows = ev.stock_rows(REPO / spec["file"], spec.get("start"), spec.get("end"))
        known = {item for _, item, _, _ in rows}
        ops = ev.npc_openings(spec["zones"], spec["ids"], known, spec.get("min_overlap", 0.6))
        flat = ev.constant_ratio_openings(ops)
        if spec["method"] == "latest" and flat:
            fail(f"{spec['name']}: one ratio in {len(flat)} openings, e.g. {flat[0][1]} in {flat[0][0]['capture_id']}")
        if spec["name"] == "Solby-Maholby" and not flat:
            fail("Solby-Maholby: the constant-ratio check does not find its fame pricing")
    if len(failures) == before:
        print("ok   constant ratio: no shop without fame shows one, Solby-Maholby does")


def check_enum_names():
    """No xi.item name in an edited shop is item_basic's name of another item (a swapped enum)."""
    files = {s["file"] for s in shops.STOCK} | {f[1] for f in shops.FAME} | {s["script"] for s in shops.NEW_SHOPS}
    files |= {"scripts/data/guild_shops.lua", "scripts/zones/Tavnazian_Safehold/npcs/Migran.lua",
              "scripts/zones/Tavnazian_Safehold/npcs/Misseulieu.lua"}
    sql = (REPO / "sql/item_basic.sql").read_text()
    names = {int(m.group(1)): m.group(2).upper() for m in re.finditer(r"VALUES \((\d+),\d+,'([a-z0-9_+\-]+)'", sql)}
    owner = collections.defaultdict(set)
    for item, n in names.items():
        owner[n].add(item)
    enum = ev.item_enum()
    before = len(failures)
    used = 0
    for f in sorted(files):
        for n in set(re.findall(r"xi\.item\.([A-Z0-9_]+)", (REPO / f).read_text())):
            used += 1
            if n in owner and enum.get(n) not in owner[n]:
                fail(f"{f}: xi.item.{n} = {enum.get(n)}, which item_basic calls {names.get(enum.get(n))}")
    if len(failures) == before:
        print(f"ok   enum names: none of {used} names in {len(files)} shop files is another item's")


def check_removed():
    """Items removed from a stock: not in the script, and missing from some retail openings."""
    enum = ev.item_enum()
    for spec in shops.STOCK:
        if not spec.get("remove"):
            continue
        rows = ev.stock_rows(REPO / spec["file"], spec.get("start"), spec.get("end"))
        have = {item for _, item, _, _ in rows}
        ops = ev.npc_openings(spec["zones"], spec["ids"], have, spec.get("min_overlap", 0.6))
        for name in spec["remove"]:
            item = enum[name]
            seen = sum(1 for o in ops if item in dict(o["items"]))
            if item in have or seen in (0, len(ops)):
                fail(f"{spec['name']}: {name} in script {item in have}, in {seen} of {len(ops)} openings")
            else:
                print(f"ok   {spec['name']}: {name} removed; retail lists it in {seen} of {len(ops)} openings")


def check_migran():
    """Migran's retail items are all in its script (Barone Manopolas is 14848)."""
    path = REPO / "scripts/zones/Tavnazian_Safehold/npcs/Migran.lua"
    have = {item: price for _, item, price, _ in ev.stock_rows(path)}
    n = 0
    for o in ev.openings():
        if o["zone_id"] == 26 and o["npc_name"] == "Migran":
            n += 1
            for item, price in o["items"]:
                if have.get(item) != price:
                    fail(f"Migran {o['capture_id']}: item {item} at {price}, script {have.get(item)}")
    print(f"ok   Migran: every item of {n} openings in its script at its price" if n else "FAIL Migran: no openings")


def main():
    check_fame()
    check_stock()
    check_carbonara()
    check_quesse_dart()
    check_chomo_ranks()
    check_shinogi()
    check_enum()
    check_new_shops()
    check_constant_ratio()
    check_enum_names()
    check_removed()
    check_migran()
    if failures:
        print(f"{len(failures)} failures")
        return 1
    print("all shop checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""
NPC shop corrections from retail captures (Mogsafe), in three parts:

    python3 -I tools/mogsafe/changes/shops/shops.py fame    # fame areas of shops that lack one
    python3 -I tools/mogsafe/changes/shops/shops.py stock   # base prices and stock
    python3 -I tools/mogsafe/changes/shops/shops.py npcs    # NPCs that open a shop in retail only
    ... --dry-run                                           # print the evidence, edit nothing

It reads only the snapshots in this directory (see tools/mogsafe/README.md). Each part prints
its evidence and makes minimal text edits to the Lua scripts. check.py checks the result.
"""

import collections
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence as ev  # noqa: E402
from evidence import REPO, MogsafeError, raise_if  # noqa: E402

# ---------------------------------------------------------------------------
# Part 1: fame areas.
#
# Each shop shows one item at several prices whose ratios to its LSB price are
# (111 - rank) / 100 for ranks 1 to 21: LSB's fame price rank (scripts/globals/shop.lua).
# The fame area is the one whose rank, read off an LSB fame shop by the same character at
# about the same time, equals this shop's rank.

FAME = [
    # name, file, zone, npc ids, fame area
    ("Amalasanda", "scripts/zones/Lower_Jeuno/npcs/Amalasanda.lua", 245, {17780858}, "NORG"),
    ("Akamafula", "scripts/zones/Lower_Jeuno/npcs/Akamafula.lua", 245, {17780857}, "NORG"),
    ("Falgima", "scripts/zones/Selbina/npcs/Falgima.lua", 248, {17793133}, "SELBINA_RABAO"),
    ("Generoit", "scripts/zones/Rabao/npcs/Generoit.lua", 247, {17788984}, "SELBINA_RABAO"),
    ("Capucine", "scripts/zones/Southern_San_dOria/npcs/Capucine.lua", 230, {17719352}, "SANDORIA"),
    ("Tahn Posbei", "scripts/zones/Kazham/npcs/Tahn_Posbei.lua", 250, {17801254}, "WINDURST"),
    ("Solby-Maholby", "scripts/zones/Norg/npcs/Solby-Maholby.lua", 252, {17809502}, "NORG"),
    # Not Kucha Malkobhi: both openings are at rank 19, which agrees with Windurst's rank but
    # shows no second rank, so it does not tell fame pricing from a flat price.
]

# A reference this many hours away or less counts; fame changes slowly, but not never.
FAME_MATCH_HOURS = 12

# Shops whose LSB prices fit no rank, so the ranks come from solving ranks and bases together.
FAME_JOINT = {"Solby-Maholby"}

# Shops given an area without a reference of that area near any opening. Solby-Maholby: two
# characters show every item at 0.92 and 1.05 of one base (ranks 19 and 6), so it prices by
# fame. No Norg reference lies within 12 hours of either; wiki.ffo.jp/html/30558.html gives
# Norg's shops the Norg formula. The Windurst ranks of both characters (19 eleven days
# earlier, 6 eight hours earlier) also agree, so the captures alone do not single out Norg.
FAME_UNCONFIRMED = {"Solby-Maholby"}


def fame_evidence(name, path, zone, ids, area):
    """[(opening, rank, {area: reference})] and the counts of agreeing and disagreeing references."""
    rows = ev.stock_rows(REPO / path)
    bases = {item: price for _, item, price, _ in rows}
    out = []
    agree = disagree = 0
    ops = ev.npc_openings({zone}, ids, set(bases))
    if name in FAME_JOINT:
        ranks = opening_ranks({"name": name, "method": "joint"}, ops, bases)
    else:
        ranks = [ev.opening_rank(o["items"], bases) for o in ops]
    for o, rank in zip(ops, ranks):
        refs = ev.references_near(o)
        out.append((o, rank, refs))
        ref = refs.get(area)
        if rank is None or ref is None or abs(ref[2]) > FAME_MATCH_HOURS:
            continue
        if ref[0] == rank:
            agree += 1
        else:
            disagree += 1
    return out, agree, disagree


def part_fame(dry):
    for name, path, zone, ids, area in FAME:
        out, agree, disagree = fame_evidence(name, path, zone, ids, area)
        ranks = sorted({r for _, r, _ in out if r is not None})
        print(f"== {name}: {len(out)} openings, ranks {ranks}; {area} agrees {agree}, disagrees {disagree}")
        for o, rank, refs in out:
            if refs:
                shown = ", ".join(f"{a} {r[0]} ({r[1]}, {r[2]:+} h)" for a, r in sorted(refs.items()))
                print(f"     {o['capture_id']} #{o['list_idx']}: rank {rank}; {shown}")
        raise_if(len(ranks) < 2, f"{name}: fewer than two ranks seen, no fame pricing shown")
        raise_if(disagree > 0 or (agree < 1 and name not in FAME_UNCONFIRMED),
                 f"{name}: {area} is not shown by the references")
        if dry:
            continue
        file = REPO / path
        text = file.read_text()
        new_call = f"xi.shop.general(player, stock, xi.fameArea.{area})"
        if new_call in text:
            continue
        raise_if(text.count("xi.shop.general(player, stock)") != 1, f"{path}: expected one shop call")
        file.write_text(text.replace("xi.shop.general(player, stock)", new_call))
        print(f"   edited {path}")


# ---------------------------------------------------------------------------
# Part 2: base prices and stock.

# method:
#   fame    the shop applies fame; each opening's rank is read from the items whose LSB base
#           fits, and every item's base must give its price at that rank in every opening
#           (newest first, back to the first disagreement, which is an earlier price).
#   joint   fame, but LSB's bases fit no rank: the ranks and bases are solved together.
#   latest  no fame; the price of the newest openings, back to the first other price.
STOCK = [
    # Tenshodo: seven LSB bases are off.
    dict(name="Amalasanda", file="scripts/zones/Lower_Jeuno/npcs/Amalasanda.lua", zones={245}, ids={17780858}, method="fame"),
    dict(name="Ghebi Damomohe", file="scripts/zones/Lower_Jeuno/npcs/Ghebi_Damomohe.lua", zones={245}, ids={17780742}, method="fame"),
    # LSB's Valeriano bases are each 1.04 times retail's: its rank-7 prices.
    dict(name="Valeriano", file="scripts/globals/shop.lua", start=r"^xi\.shop\.handleValerianoShop", end=r"^end",
         zones={230, 236, 241}, ids={17719424, 17743966, 17764525}, method="joint"),
    # LSB's Solby-Maholby prices were one character's rank-6 prices; see FAME_UNCONFIRMED.
    dict(name="Solby-Maholby", file="scripts/zones/Norg/npcs/Solby-Maholby.lua", zones={252}, ids={17809502}, method="joint"),
    dict(name="Generoit", file="scripts/zones/Rabao/npcs/Generoit.lua", zones={247}, ids={17788984}, method="fame"),
    # Nation and other fame shops with an LSB base outside what retail shows.
    *[dict(name=n, file=f, zones={z}, ids={i}, method="fame") for n, f, z, i in [
        ("Ciqala", "scripts/zones/Bastok_Markets/npcs/Ciqala.lua", 235, 17739799),
        ("Peritrage", "scripts/zones/Bastok_Markets/npcs/Peritrage.lua", 235, 17739800),
        ("Zhikkom", "scripts/zones/Bastok_Markets/npcs/Zhikkom.lua", 235, 17739798),
        ("Olwyn", "scripts/zones/Bastok_Markets/npcs/Olwyn.lua", 235, 17739805),
        ("Mjoll", "scripts/zones/Bastok_Markets/npcs/Mjoll.lua", 235, 17739804),
        ("Sororo", "scripts/zones/Bastok_Markets/npcs/Sororo.lua", 235, 17739807),
        ("Zaira", "scripts/zones/Bastok_Markets/npcs/Zaira.lua", 235, 17739806),
        ("Galvin", "scripts/zones/Port_Bastok/npcs/Galvin.lua", 236, 17743906),
        ("Numa", "scripts/zones/Port_Bastok/npcs/Numa.lua", 236, 17743907),
        ("Sawyer", "scripts/zones/Port_Bastok/npcs/Sawyer.lua", 236, 17743887),
        ("Neigepance", "scripts/zones/Bastok_Mines/npcs/Neigepance.lua", 234, 17735733),
        ("Gelzerio", "scripts/zones/Bastok_Mines/npcs/Gelzerio.lua", 234, 17735725),
        ("Boytz", "scripts/zones/Bastok_Mines/npcs/Boytz.lua", 234, 17735724),
        ("Tomasa", "scripts/zones/Metalworks/npcs/Tomasa.lua", 237, 17748005),
        ("Ness Rugetomal", "scripts/zones/Windurst_Waters/npcs/Ness_Rugetomal.lua", 238, 17752101),
        ("Upih Khachla", "scripts/zones/Windurst_Waters/npcs/Upih_Khachla.lua", 238, 17752098),
        ("Aroro", "scripts/zones/Port_Windurst/npcs/Aroro.lua", 240, 17760312),
        ("Hohbiba-Mubiba", "scripts/zones/Port_Windurst/npcs/Hohbiba-Mubiba.lua", 240, 17760313),
        ("Kususu", "scripts/zones/Port_Windurst/npcs/Kususu.lua", 240, 17760311),
        ("Mono Nchaa", "scripts/zones/Windurst_Woods/npcs/Mono_Nchaa.lua", 241, 17764455),
        ("Quesse", "scripts/zones/Windurst_Woods/npcs/Quesse.lua", 241, 17764454),
        ("Thadiene", "scripts/zones/Southern_San_dOria/npcs/Thadiene.lua", 230, 17719355),
        ("Ostalie", "scripts/zones/Southern_San_dOria/npcs/Ostalie.lua", 230, 17719351),
        ("Arlenne", "scripts/zones/Northern_San_dOria/npcs/Arlenne.lua", 231, 17723446),
        ("Regine", "scripts/zones/Port_San_dOria/npcs/Regine.lua", 232, 17727507),
        ("Dohdjuma", "scripts/zones/Selbina/npcs/Dohdjuma.lua", 248, 17793041),
        ("Graine", "scripts/zones/Mhaura/npcs/Graine.lua", 249, 17797130),
        ("Toji Mumosulah", "scripts/zones/Kazham/npcs/Toji_Mumosulah.lua", 250, 17801278),
    ]],
    # No fame: retail's prices differ, or changed since LSB's.
    *[dict(name=n, file=f, zones={z}, ids={i}, method="latest") for n, f, z, i in [
        ("Dwago", "scripts/zones/Aht_Urhgan_Whitegate/npcs/Dwago.lua", 50, 16982093),
        ("Chichiroon", "scripts/zones/Nashmau/npcs/Chichiroon.lua", 53, 16994373),
        ("Mamaroon", "scripts/zones/Nashmau/npcs/Mamaroon.lua", 53, 16994346),
        ("Poporoon", "scripts/zones/Nashmau/npcs/Poporoon.lua", 53, 16994349),
        ("Hasim", "scripts/zones/Lower_Jeuno/npcs/Hasim.lua", 245, 17780866),
        ("Susu", "scripts/zones/Lower_Jeuno/npcs/Susu.lua", 245, 17780867),
        ("Gekko", "scripts/zones/Port_Jeuno/npcs/Gekko.lua", 246, 17784834),
    ]],
    dict(name="Outpost vendors", file="scripts/globals/shop.lua", start=r"^xi\.shop\.outpost = function", end=r"^end",
         zones={118, 126}, ids={17261160, 17293732}, method="latest"),
    # Odoba sells the alchemy guild's 24/8 stock.
    dict(name="Odoba", file="scripts/globals/shop.lua", start=r"^    \[xi\.skill\.ALCHEMY\] =", end=r"^    },",
         zones={234}, ids={17735715}, method="latest"),
    dict(name="Curio Vendor Moogle", file="scripts/globals/shop.lua", start=r"^xi\.shop\.curioVendorMoogleStock =", end=r"^}",
         zones={232, 236, 240}, ids={17727683, 17727684, 17727681, 17744216, 17744213, 17744215, 17760537, 17760533, 17760535},
         # Its equipment openings list 28 items LSB lacks beside 36 it has.
         method="latest", min_overlap=0.5),
    dict(name="Chomo Jinjahl", file="scripts/globals/shop.lua", start=r"^    \[xi\.skill\.COOKING\] =", end=r"^    },",
         zones={238}, ids={17752140}, method="latest",
         add=[  # item, insert after, the rank comes from guild_info
             ("SPRIG_OF_HOLY_BASIL", "BAG_OF_RYE_FLOUR"),
             ("ONZ_OF_CORIANDER", "AZUKI_BEAN"),
             ("PAIR_OF_NOPALES", "ONZ_OF_CORIANDER"),
             ("JAR_OF_FISH_STOCK", "HANDFUL_OF_DRIED_BONITO"),
             ("KONJAK_TUBER", "JAR_OF_FISH_STOCK"),
             ("DAIKON", "KONJAK_TUBER"),
         ]),
    dict(name="Green Thumb Moogle", file="scripts/zones/Mog_Garden/npcs/Green_Thumb_Moogle.lua",
         # Openings by characters further in Mog Garden list up to 35 items, most conditional,
         # so its own stock can be a third of a list; its second list (fish, 0 overlap) is out.
         zones={280}, ids={17924124, 17924125}, method="latest", min_overlap=0.3,
         add=[
             ("LUGWORM", "BAG_OF_WILDGRASS_SEEDS"),
             ("LITTLE_WORM", "LUGWORM"),
             ("FLASK_OF_DISTILLED_WATER", "LITTLE_WORM"),
             ("CLUMP_OF_MOKO_GRASS", "FLASK_OF_DISTILLED_WATER"),
             ("CLUMP_OF_FLORID_LEAF_MOLD", "CLUMP_OF_MOKO_GRASS"),
             ("VIAL_OF_ROCKOIL", "CLUMP_OF_FLORID_LEAF_MOLD"),
         ],
         # 11th Anniversary Campaign items: listed in some openings only (campaign periods).
         remove=["CHESTNUT_TREE_SAP", "MONARCH_BEETLE_SALIVA", "GOLDEN_SEED_POUCH"]),
]

# Enum entries this part needs: name, id. A renumbered entry moves to keep the ids in order. SCROLL_OF_MIGAWARI_ICHI named 4968, which is
# Kakka: Ichi (sql/item_basic.sql); Solby-Maholby, its only user, sells Migawari: Ichi (4969).
ENUM_FIXES = [
    # Gekko: the two names were swapped (item_basic 188 is copy_of_acolytes_grief, 189
    # copy_of_autumns_end_in_gustaberg).
    ("COPY_OF_ACOLYTES_GRIEF", 188),
    ("COPY_OF_AUTUMNS_END_IN_GUSTABERG", 189),
    # Migran and Misseulieu: 14858 is Shade Mittens; retail's Migran lists 14848, Barone Manopolas.
    ("BARONE_MANOPOLAS", 14848),
    ("SCROLL_OF_MIGAWARI_ICHI", 4969),
    ("SCROLL_OF_KAKKA_ICHI", 4968),
    ("DISH_OF_SPAGHETTI_CARBONARA", 5190),
    ("KONJAK_TUBER", 6501),
    ("DAIKON", 6503),
    ("CLUMP_OF_FLORID_LEAF_MOLD", 9000),
    ("VIAL_OF_ROCKOIL", 9001),
]

# The Curio Vendor Moogle lists Carbonara (5190) to every character whose foodstuffs show
# Rhapsody in Fuchsia items, and Homemade Carbonara (5706, an Ex quest item) to none.
CURIO_REPLACE = ("DISH_OF_HOMEMADE_CARBONARA", "DISH_OF_SPAGHETTI_CARBONARA")

# Quesse lists Darts to every character at every conquest rank (LSB: place 2, rank 1 or 2 only).
QUESSE_DART = ("scripts/zones/Windurst_Woods/npcs/Quesse.lua", "DART", 2, 3)

# Guilds that buy Shinogi in retail and never sell it. Each has the row commented out.
SHINOGI = ["Jirokichi", "Silver_Owl", "Tsutsuroon"]
SHINOGI_NPCS = {"Jirokichi": 17809446, "Silver_Owl": 17743883, "Tsutsuroon": 16994370}


def opening_ranks(spec, ops, bases):
    if spec["method"] == "fame":
        return [ev.opening_rank(o["items"], bases) for o in ops]
    if spec["method"] == "joint":
        vectors = []
        index = {}
        for o in ops:
            key = tuple(o["items"])
            if key not in index:
                index[key] = len(vectors)
                vectors.append(dict(o["items"]))
        sols = ev.joint_solve(vectors)
        raise_if(len(sols) != 1, f"{spec['name']}: {len(sols)} joint solutions, need exactly one")
        ranks = sols[0][0]
        return [ranks[index[tuple(o["items"])]] for o in ops]
    return [None] * len(ops)


def stock_targets(spec):
    """{item: (current, target, note)} for every row of the spec's stock, and the openings."""
    path = REPO / spec["file"]
    rows = ev.stock_rows(path, spec.get("start"), spec.get("end"))
    bases = {item: price for _, item, price, _ in rows}
    enum = ev.item_enum()
    adds = {enum[a]: a for a, _ in spec.get("add", [])}
    known = set(bases) | set(adds)
    ops = ev.npc_openings(spec["zones"], spec["ids"], known, spec.get("min_overlap", 0.6))
    raise_if(not ops, f"{spec['name']}: no openings")
    if spec["method"] == "latest":
        flat = ev.constant_ratio_openings(ops)
        raise_if(flat, f"{spec['name']}: every item at one ratio to its newest price in "
                       f"{[(o['capture_id'], r) for o, r in flat][:5]}; that is fame pricing, not a price change")
    ranks = opening_ranks(spec, ops, bases)
    obs = collections.defaultdict(list)
    for o, r in zip(ops, ranks):
        if spec["method"] in ("fame", "joint") and r is None:
            continue
        for item, price in o["items"]:
            obs[item].append((o["ts_ms"], price, r))
    out = {}
    for item, cur in list(bases.items()) + [(i, None) for i in adds]:
        if item not in obs:
            continue
        if spec["method"] == "latest":
            price, run = ev.latest_regime([(t, p) for t, p, _ in obs[item]])
            target = price
            note = f"{len(run)} newest of {len(obs[item])} openings at {price}"
        else:
            lo, hi, used, dropped = ev.fame_base(obs[item])
            target = cur if cur is not None and lo <= cur <= hi else lo
            note = f"base {lo}..{hi} from {used} openings" + (f" ({dropped} older dropped)" if dropped else "")
        out[item] = (cur, target, note)
    return rows, out, ops, ranks


def set_number(line, old, new):
    """Replace the price token, keeping the column right-aligned when the width changes."""
    m = ev.ROW.match(line)
    raise_if(int(m.group("price")) != old, f"unexpected price in: {line}")
    sep = m.group("sep")
    diff = len(str(new)) - len(str(old))
    if diff > 0 and len(sep) - 1 >= diff + 1:
        sep = sep[:len(sep) - diff]
    elif diff < 0:
        sep = sep + " " * (-diff)
    return f"{m.group('pre')}{m.group('item')}{sep}{new}{m.group('rest')}"


def add_rows(path, spec, targets, rows):
    """Insert each added item after its anchor row, copying the anchor's layout."""
    enum = ev.item_enum()
    lines = path.read_text().split("\n")
    present = {item for _, item, _, _ in ev.stock_rows(path, spec.get("start"), spec.get("end"))}
    for name, after in spec.get("add", []):
        item = enum[name]
        if item in present:
            continue
        raise_if(item not in targets, f"{spec['name']}: no evidence for {name}")
        price = targets[item][1]
        cur_rows = ev.stock_rows(path, spec.get("start"), spec.get("end"))
        anchor = next((r for r in cur_rows if r[1] == enum[after]), None)
        raise_if(anchor is None, f"{spec['name']}: anchor {after} not in stock")
        idx, _, _, aline = anchor
        m = ev.ROW.match(aline)
        rest = m.group("rest")
        if spec["name"] == "Chomo Jinjahl":
            rank = CHOMO_RANKS[item]
            rest = re.sub(r"xi\.craftRank\.[A-Z]+\s*", f"xi.craftRank.{rank:<11}", rest)
        rest = re.sub(r"\s*--.*$", "", rest)
        item_tok = f"xi.item.{name}"
        width = len(m.group("item")) + len(m.group("sep")) + len(str(m.group("price")))
        body = f"{item_tok}, "
        new_line = f"{m.group('pre')}{body}{str(price).rjust(max(1, width - len(body)))}{rest}"
        lines = path.read_text().split("\n")
        lines.insert(idx + 1, new_line)
        path.write_text("\n".join(lines))
        present.add(item)
        print(f"   added {name} at {price}")


CRAFT_RANKS = ["AMATEUR", "RECRUIT", "INITIATE", "NOVICE", "APPRENTICE", "JOURNEYMAN",
               "CRAFTSMAN", "ARTISAN", "ADEPT", "VETERAN", "EXPERT", "AUTHORITY", "LUMINARY"]
CHOMO_RANKS = {}


def chomo_ranks():
    """Guild rank each Chomo Jinjahl item needs, from the GuildInfo retail sends with it."""
    seen = collections.defaultdict(set)
    for row in ev.records("chomo_guild_info"):
        seen[row["item_id"]].add(row["guild_info"])
    out = {}
    for item, infos in seen.items():
        raise_if(len(infos) != 1, f"Chomo Jinjahl item {item}: GuildInfo {sorted(infos)}")
        info = infos.pop()
        # LSB sends (rank + 1) * 100 (src/map/packets/s2c/0x03c_shop_list.cpp); retail sends 0
        # for an item with no rank, which LSB writes as AMATEUR.
        out[item] = CRAFT_RANKS[max(0, info // 100 - 1)]
    return out


def fix_enum(dry):
    """Set each ENUM_FIXES name to its id, at the place in the enum that keeps ids in order."""
    path = ev.ITEM_ENUM_PATH
    lines = path.read_text().split("\n")
    for name, item in ENUM_FIXES:
        have = [i for i, ln in enumerate(lines) if re.match(rf"^\s+{name}\s*=", ln)]
        if have:
            if int(re.match(r"^\s+\w+\s*=\s*(\d+),", lines[have[0]]).group(1)) == item:
                continue
            del lines[have[0]]
        # Insert before the first entry with a higher id, in the enum's own alignment.
        pos = next(i for i, ln in enumerate(lines)
                   if (mm := re.match(r"^\s+[A-Z0-9_]+\s*=\s*(\d+),", ln)) and int(mm.group(1)) > item)
        width = len(re.match(r"^(\s+[A-Z0-9_]+\s*)=", lines[pos]).group(1))
        lines.insert(pos, f"{('    ' + name).ljust(width)}= {item},")
        print(f"   enum {name} = {item}" + ("" if have else " (new)"))
    if not dry:
        path.write_text("\n".join(lines))
    # A dry run reads the enum as it would be.
    ev._cache["enum"] = {m.group(1): int(m.group(2)) for ln in lines
                         if (m := re.match(r"^\s+([A-Z0-9_]+)\s*=\s*(\d+),", ln))}


def part_stock(dry):
    fix_enum(dry)
    CHOMO_RANKS.update(chomo_ranks())
    for spec in STOCK:
        path = REPO / spec["file"]
        rows, targets, ops, ranks = stock_targets(spec)
        ranked = sum(1 for r in ranks if r is not None)
        print(f"== {spec['name']}: {len(ops)} openings ({ranked} ranked), method {spec['method']}")
        changes = {item: t for item, t in targets.items() if t[0] is not None and t[0] != t[1]}
        for item, (cur, target, note) in sorted(changes.items()):
            print(f"   {item}: {cur} -> {target}  ({note})")
        for name, _ in spec.get("add", []):
            item = ev.item_enum()[name]
            seen = sum(1 for o in ops if item in dict(o["items"]))
            first = min((o["ts_ms"] for o in ops if item in dict(o["items"])), default=None)
            since = [o for o in ops if first is not None and o["ts_ms"] >= first]
            raise_if(seen != len(since) or seen < 2,
                     f"{spec['name']}: {name} is in {seen} of the {len(since)} openings since it first shows")
            print(f"   add {name} ({item}) at {targets[item][1]}: in all {seen} openings since it first shows")
        removed = set()
        for name in spec.get("remove", []):
            item = ev.item_enum()[name]
            seen = [o for o in ops if item in dict(o["items"])]
            raise_if(len(seen) == len(ops), f"{spec['name']}: {name} is in every opening")
            days = sorted({time.strftime("%Y-%m-%d", time.gmtime(o["ts_ms"] / 1000)) for o in seen})
            print(f"   remove {name} ({item}): in {len(seen)} of {len(ops)} openings, on {', '.join(days)}")
            removed.add(item)
        if dry:
            continue
        lines = path.read_text().split("\n")
        for idx, item, price, line in rows:
            if item in changes:
                lines[idx] = set_number(line, price, changes[item][1])
        lines = [ln for i, ln in enumerate(lines) if not any(i == idx and item in removed for idx, item, _, _ in rows)]
        path.write_text("\n".join(lines))
        add_rows(path, spec, targets, rows)

    curio_and_quesse(dry)
    shinogi(dry)


def curio_and_quesse(dry):
    # Carbonara: evidence is the foodstuff openings; the check is in check.py.
    path = REPO / "scripts/globals/shop.lua"
    text = path.read_text()
    old, new = CURIO_REPLACE
    if f"xi.item.{old}," in text:
        raise_if(text.count(f"xi.item.{old},") != 1, "Carbonara: expected one row")
        # Keep the price column where it is: the new name is longer by this many characters.
        m = re.search(rf"xi\.item\.{old},(\s+)", text)
        pad = m.group(1)
        grow = len(new) - len(old)
        raise_if(len(pad) <= grow, "Carbonara: no room to keep the column")
        text = text.replace(m.group(0), f"xi.item.{new},{pad[:len(pad) - grow]}")
        print("   Curio Vendor Moogle: Homemade Carbonara -> Carbonara")
        if not dry:
            path.write_text(text)
    qpath, name, old_place, new_place = QUESSE_DART
    q = (REPO / qpath).read_text()
    pat = re.compile(rf"(\{{ xi\.item\.{name},\s+\d+, ){old_place}( \}})")
    if pat.search(q):
        print(f"   Quesse: {name} place {old_place} -> {new_place}")
        if not dry:
            (REPO / qpath).write_text(pat.sub(rf"\g<1>{new_place}\g<2>", q))


def keep_width(text, key, value):
    """Set `key = <number>` to value, padding with spaces so the columns after it stay put."""
    m = re.search(rf"{key} = (\d+)(,?)(\s*)", text)
    old = m.group(1) + m.group(2) + m.group(3)
    new = f"{value}{m.group(2)}"
    new = new + " " * max(1, len(old) - len(new))
    return text[:m.start(1)] + new + text[m.end(3):]


def shinogi(dry):
    """
    Each guild's commented-out Shinogi row becomes a row that never stocks it (targetStock 0):
    retail lists it only in what the guild buys, at 5400 with none in stock. That is the price
    LSB's calcSellPrice gives at stock 0: 1.5 times the item's base, 3600 (sql/item_basic.sql).
    buyMax is what the guild would charge; it is never charged here and keeps its old value.
    """
    by_npc = collections.defaultdict(set)
    for r in ev.records("guild_shinogi"):
        by_npc[r["npc_id"]].add((r["kind"], r["price"], r["stock"], r["max"]))
    path = REPO / "scripts/data/guild_shops.lua"
    lines = path.read_text().split("\n")
    for guild in SHINOGI:
        start = next(i for i, ln in enumerate(lines) if ln.startswith(f"    ['{guild}'] ="))
        end = next(i for i in range(start + 1, len(lines)) if lines[i].startswith("    },"))
        if any(re.match(r"^\s+\{ id = xi\.item\.SHINOGI,", lines[i]) for i in range(start, end)):
            continue
        idx = next(i for i in range(start, end) if re.match(r"^\s+-- \{ id = xi\.item\.SHINOGI,", lines[i]))
        row = re.sub(r"^(\s+)-- ", r"\1", lines[idx])
        max_stock = int(re.search(r"maxStock = (\d+)", row).group(1))
        seen = by_npc[SHINOGI_NPCS[guild]]
        raise_if(seen != {("guild_buys", 5400, 0, max_stock)}, f"{guild}: Shinogi rows {sorted(seen)}")
        print(f"   {guild}: buys Shinogi at 5400 with none in stock, max {max_stock}; never sells it")
        row = keep_width(row, "targetStock", 0)
        row = re.sub(r"\},\s*--.*$", "}, -- never sold in retail; bought at 5400, calcSellPrice's 1.5 times base 3600 at stock 0", row)
        lines[idx] = row
    if not dry:
        path.write_text("\n".join(lines))


# ---------------------------------------------------------------------------
# Part 3: NPCs that open a shop in retail and have none in LSB.

NEW_SHOPS = [
    # The NPC at 17830112 (Bernegeois in LSB and in captures since 2024) sells these; captures
    # from 2018 to 2020 show the same list at 17830111 under the name Stavalian, because retail
    # renumbered the zone's NPCs. Ulbuconut Milk shows in some openings only, by the same
    # character, so it is left out.
    dict(name="Bernegeois", zone=257, ids={17830112}, since_ms=1704067200000, script="scripts/zones/Eastern_Adoulin/npcs/Bernegeois.lua",
         items=["BOTTLE_OF_FRONTIER_SODA", "BAR_OF_CAMPFIRE_CHOCOLATE", "TRAIL_COOKIE", "PIECE_OF_CASCADE_CANDY",
                "SLICE_OF_GRILLED_HARE", "BOWL_OF_MUSHROOM_SOUP", "CUP_OF_CHOCOMILK", "POT_OF_SAN_DORIAN_TEA"]),
    # The NPC at 17830113 (Malgrom); 2019 and 2020 captures show its list at 17830112.
    dict(name="Malgrom", zone=257, ids={17830113}, since_ms=1704067200000, script="scripts/zones/Eastern_Adoulin/npcs/Malgrom.lua",
         items=["SENROH_SKEWER", "ROAST_CARP", "NEBIMONITE_BAKE", "ROAST_TROUT"]),
]

NPC_ENUM = [
    ("TRAIL_COOKIE", 5940),
    ("BAR_OF_CAMPFIRE_CHOCOLATE", 5941),
    ("PIECE_OF_CASCADE_CANDY", 5942),
    ("BOTTLE_OF_FRONTIER_SODA", 5944),
    ("SENROH_SKEWER", 5982),
]

NPC_TEMPLATE = """-----------------------------------
-- Area: Eastern Adoulin (257)
--  NPC: {name}
-- !pos {pos} 257
-----------------------------------
---@type TNpcEntity
local entity = {{}}

entity.onTrigger = function(player, npc)
    local stock =
    {{
{rows}
    }}

    xi.shop.general(player, stock)
end

return entity
"""


def new_shop_evidence(spec):
    enum = ev.item_enum()
    want = [enum[n] for n in spec["items"]]
    ops = [o for o in ev.openings()
           if o["zone_id"] == spec["zone"] and o["npc_id"] in spec["ids"] and o["ts_ms"] >= spec["since_ms"]]
    raise_if(len(ops) < 2, f"{spec['name']}: {len(ops)} openings")
    prices = collections.defaultdict(set)
    for o in ops:
        items = dict(o["items"])
        missing = [i for i in want if i not in items]
        raise_if(missing, f"{spec['name']}: opening {o['capture_id']} lacks {missing}")
        for i in want:
            prices[i].add(items[i])
    for i in want:
        raise_if(len(prices[i]) != 1, f"{spec['name']}: item {i} at {sorted(prices[i])}")
    return ops, {i: prices[i].pop() for i in want}


def part_npcs(dry):
    path = ev.ITEM_ENUM_PATH
    global ENUM_FIXES
    saved = ENUM_FIXES
    ENUM_FIXES = NPC_ENUM
    fix_enum(dry)
    ENUM_FIXES = saved
    for spec in NEW_SHOPS:
        ops, prices = new_shop_evidence(spec)
        print(f"== {spec['name']}: {len(ops)} openings since 2024, {len(set(o['capture_id'] for o in ops))} captures")
        for n in spec["items"]:
            print(f"   {n}: {prices[ev.item_enum()[n]]}")
        script = REPO / spec["script"]
        if dry or script.exists():
            continue
        width = max(len(n) for n in spec["items"]) + len("xi.item.,")
        pwidth = max(len(str(p)) for p in prices.values())
        rows = "\n".join(
            f"        {{ {('xi.item.' + n + ',').ljust(width)} {str(prices[ev.item_enum()[n]]).rjust(pwidth)} }},"
            for n in spec["items"])
        pos = NPC_POS[spec["name"]]
        script.write_text(NPC_TEMPLATE.format(name=spec["name"], pos=pos, rows=rows))
        print(f"   wrote {spec['script']}")


# Positions from data/zones/eastern_adoulin/npcs.yaml.
NPC_POS = {"Bernegeois": "-70.618 -0.150 -5.839", "Malgrom": "-131.978 0.000 -5.342"}


def main(argv):
    dry = "--dry-run" in argv
    parts = [a for a in argv if not a.startswith("--")]
    raise_if(len(parts) != 1 or parts[0] not in ("fame", "stock", "npcs"), "usage: shops.py fame|stock|npcs [--dry-run]")
    {"fame": part_fame, "stock": part_stock, "npcs": part_npcs}[parts[0]](dry)
    return 0


if __name__ == "__main__":
    from tools.mogsafe.common import run_cli
    run_cli(main)

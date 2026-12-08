"""
Retail evidence for NPC shops, read only from this change's snapshots.

Shared by shops.py (which edits the scripts) and check.py (which checks the edited scripts
against the same evidence). Standard library only.
"""

import collections
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.mogsafe.common import MogsafeError  # noqa: E402
from tools.mogsafe.snapshot import Change  # noqa: E402

CHANGE = Change(Path(__file__).resolve().parent)

# Price rank 1 to 21 (scripts/globals/shop.lua getPriceRank); price = base * (111 - rank) / 100.
RANKS = range(1, 22)

# Same character, at most this far apart, for comparing price ranks across shops.
SAME_CHARACTER_WINDOW_MS = 3 * 86400 * 1000


def price_at(base, rank):
    return max(1, base * (111 - rank) // 100)


def base_interval(price, rank):
    """Every base that shows `price` at `rank`, as (lo, hi); None when any base does (price 1)."""
    if price <= 1:
        return None
    k = 111 - rank
    return -(-100 * price // k), -(-100 * (price + 1) // k) - 1


# ---------------------------------------------------------------------------
# Snapshots

_cache = {}


def records(name):
    if name not in _cache:
        _cache[name] = CHANGE.load(name).records()
    return _cache[name]


def openings():
    """Every NPC shop opening, items as [(item, price)] in shop order."""
    if "openings_t" not in _cache:
        out = []
        for row in records("openings"):
            row = dict(row)
            row["items"] = [tuple(x) for x in row["items"]]
            out.append(row)
        out.sort(key=lambda r: (r["ts_ms"], r["capture_id"], r["list_idx"]))
        _cache["openings_t"] = out
    return _cache["openings_t"]


def lsb_bases():
    """{npc_id: {item: base}} from Mogsafe's LSB load, for the reference shops only."""
    if "lsb_bases" not in _cache:
        out = collections.defaultdict(dict)
        names = {}
        for row in records("lsb_shop"):
            if row["item"] == 0:
                names[row["npc_id"]] = (row["name"], row["zone_id"])
                continue
            m = re.match(r"(\d+) gil", row["note"] or "")
            if m and "by fame" in row["note"]:
                out[row["npc_id"]][row["item"]] = int(m.group(1))
            names.setdefault(row["npc_id"], (row["name"], row["zone_id"]))
        _cache["lsb_bases"] = (dict(out), names)
    return _cache["lsb_bases"]


# ---------------------------------------------------------------------------
# Ranks

def fits(items, bases):
    """{rank: number of items whose price fits base at rank}, number of items with a base."""
    known = [(bases[i], p) for i, p in items if i in bases]
    return {r: sum(1 for b, p in known if price_at(b, r) == p) for r in RANKS}, len(known)


def opening_rank(items, bases, min_items=3, min_share=0.6):
    """The one rank that the most items fit, if it is unique and fits enough of them; else None."""
    f, n = fits(items, bases)
    if n == 0:
        return None
    best = max(f.values())
    tops = [r for r in RANKS if f[r] == best]
    if len(tops) != 1 or best < min(min_items, n) or best < min_share * n:
        return None
    return tops[0]


# Fame area of each reference shop's zone (shop.lua's nation, Selbina/Rabao and Norg ranks).
ZONE_AREA = {}
for _z in (230, 231, 232):
    ZONE_AREA[_z] = "SANDORIA"
for _z in (234, 235, 236, 237):
    ZONE_AREA[_z] = "BASTOK"
for _z in (238, 239, 240, 241, 249, 250):
    ZONE_AREA[_z] = "WINDURST"
for _z in (247, 248):
    ZONE_AREA[_z] = "SELBINA_RABAO"
ZONE_AREA[252] = "NORG"

# Fame shops that are not references: regional vendors (their retail prices do not follow the
# rank formula from LSB's bases), the Valeriano troupe (its LSB bases are rank-7 prices), and
# the shops this change gives a fame area (they are what is being tested).
NOT_REFERENCE = {
    "Valeriano",
    "Amalasanda", "Akamafula", "Falgima", "Generoit", "Capucine", "Tahn Posbei", "Kucha Malkobhi",
}


def regional_names():
    src = (REPO / "scripts/globals/shop.lua").read_text()
    blk = src[src.index("local regionalVendorTable"):]
    blk = blk[:blk.index("\n}\n")]
    return {n.strip().replace("_", " ") for n in re.findall(r"\['([^']+)'\]\s*=", blk)}


def reference_ranks():
    """[(character_key, ts_ms, area, rank, npc_name, capture_id)] from LSB fame shops."""
    if "refs" in _cache:
        return _cache["refs"]
    bases, names = lsb_bases()
    skip = NOT_REFERENCE | regional_names()
    out = []
    for o in openings():
        npc = o["npc_id"]
        if npc not in bases or o["character_key"] is None:
            continue
        name, zone = names.get(npc, ("", o["zone_id"]))
        if name in skip or (o["npc_name"] and o["npc_name"] != name):
            continue
        f, n = fits(o["items"], bases[npc])
        if n < 3:
            continue
        full = [r for r in RANKS if f[r] == n]
        if len(full) != 1:
            continue
        area = "NORG" if name == "Ghebi Damomohe" else ZONE_AREA.get(zone)
        if area:
            out.append((o["character_key"], o["ts_ms"], area, full[0], name, o["capture_id"]))
    _cache["refs"] = out
    return out


def references_near(opening, window=SAME_CHARACTER_WINDOW_MS):
    """{area: (rank, npc, hours apart, capture)} of the closest reference per area, same character."""
    best = {}
    for ck, ts, area, rank, name, cap in reference_ranks():
        if ck != opening["character_key"] or abs(ts - opening["ts_ms"]) > window:
            continue
        dt = (ts - opening["ts_ms"]) / 3600000
        if area not in best or abs(dt) < abs(best[area][2]):
            best[area] = (rank, name, round(dt, 1), cap)
    return best


# ---------------------------------------------------------------------------
# Selecting one NPC's openings

def npc_openings(zone_ids, npc_ids, stock_items, min_overlap=0.6):
    """
    Openings of one NPC: in its zone, from one of its ids, and listing mostly its own stock.
    Retail renumbers NPC ids between client versions, so an id alone can be another NPC's in
    an older capture; the stock overlap rejects those.
    """
    out = []
    for o in openings():
        if o["zone_id"] not in zone_ids or o["npc_id"] not in npc_ids:
            continue
        items = [i for i, _ in o["items"]]
        if not items:
            continue
        if sum(1 for i in items if i in stock_items) < min_overlap * len(items):
            continue
        out.append(o)
    return out


def latest_regime(observations):
    """
    observations: [(ts_ms, price)] of one item. The price of the newest observation, and the
    observations since that price began without a break (newest first). Older observations at
    another price are an earlier price, not a conflict.
    """
    obs = sorted(observations, key=lambda x: -x[0])
    price = obs[0][1]
    run = []
    for ts, p in obs:
        if p != price:
            break
        run.append((ts, p))
    return price, run


def constant_ratio_openings(ops, min_items=3, min_price=50, tolerance=0.01):
    """
    Openings of a shop without fame in which every item's price is one ratio, other than 1, of
    its price in the newest opening that lists it: [(opening, ratio)]. A price change moves some
    items; fame moves all of them by (111 - rank) / 100. Items under min_price are left out,
    because rounding to whole gil hides the ratio.
    """
    newest = {}
    for o in sorted(ops, key=lambda o: o["ts_ms"]):
        for item, price in o["items"]:
            newest[item] = price
    out = []
    for o in ops:
        ratios = [p / newest[i] for i, p in o["items"] if newest[i] >= min_price]
        if len(ratios) < min_items or any(abs(r - 1) < 1e-9 for r in ratios):
            continue
        if max(ratios) - min(ratios) <= tolerance:
            out.append((o, round(sum(ratios) / len(ratios), 3)))
    return out


def fame_base(observations):
    """
    observations: [(ts_ms, price, rank)] of one item, newest first after sorting. Intersects the
    base intervals from the newest observation backwards while they agree. Returns
    (lo, hi, used, dropped): the bases every used observation allows.
    """
    obs = sorted(observations, key=lambda x: -x[0])
    lo, hi = 0, 10**12
    used = 0
    for ts, p, r in obs:
        iv = base_interval(p, r)
        if iv is None:
            used += 1
            continue
        a, b = max(lo, iv[0]), min(hi, iv[1])
        if a > b:
            break
        lo, hi = a, b
        used += 1
    return lo, hi, used, len(obs) - used


def joint_solve(vectors):
    """
    Ranks for openings whose bases are all unknown: every assignment of one rank per distinct
    price vector under which each item has one base. vectors: [{item: price}].
    Returns [(ranks, {item: (lo, hi)})].
    """
    sols = []

    def rec(i, ranks, ivs):
        if i == len(vectors):
            sols.append((tuple(ranks), dict(ivs)))
            return
        for r in RANKS:
            new = dict(ivs)
            ok = True
            for it, p in vectors[i].items():
                iv = base_interval(p, r)
                if iv is None:
                    continue
                a, b = new.get(it, (0, 10**12))
                a, b = max(a, iv[0]), min(b, iv[1])
                if a > b:
                    ok = False
                    break
                new[it] = (a, b)
            if ok:
                rec(i + 1, ranks + [r], new)

    rec(0, [], {})
    return sols


# ---------------------------------------------------------------------------
# Lua stock blocks

ITEM_ENUM_PATH = REPO / "scripts/enum/item.lua"


def item_enum():
    if "enum" not in _cache:
        text = ITEM_ENUM_PATH.read_text()
        _cache["enum"] = {m.group(1): int(m.group(2))
                          for m in re.finditer(r"^\s+([A-Z0-9_]+)\s*=\s*(\d+),", text, re.M)}
    return _cache["enum"]


ROW = re.compile(r"^(?P<pre>\s*(?:table\.insert\(stock,\s*)?\{\s*)(?P<item>xi\.item\.[A-Z0-9_]+|\d+)(?P<sep>,\s*)(?P<price>\d+)(?P<rest>.*)$")


def stock_rows(path, start=None, end=None):
    """
    The stock rows of a Lua file, optionally between the first line matching `start` and the
    next line matching `end`: [(index, item_id, price, line)]. Rows are `{ xi.item.X, price ... }`
    or `{ id, price ... }`; a commented-out row is not a row.
    """
    lines = Path(path).read_text().split("\n")
    lo, hi = 0, len(lines)
    if start:
        lo = next(i for i, ln in enumerate(lines) if re.search(start, ln))
        if end:
            hi = next(i for i in range(lo + 1, len(lines)) if re.search(end, lines[i]))
    enum = item_enum()
    out = []
    for i in range(lo, hi):
        m = ROW.match(lines[i])
        if not m:
            continue
        tok = m.group("item")
        item = enum[tok[len("xi.item."):]] if tok.startswith("xi.item.") else int(tok)
        out.append((i, item, int(m.group("price")), lines[i]))
    return out


def raise_if(cond, msg):
    if cond:
        raise MogsafeError(msg)

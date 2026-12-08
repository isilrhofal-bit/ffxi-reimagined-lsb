"""
Checks the shop scripts against the snapshots, without a database:

    python3 -I tools/mogsafe/changes/shops/check.py

For every shop this change edited, it reads the stock from the Lua script as it now stands
and recomputes each price retail showed: the base at the opening's price rank for a fame shop,
the base itself otherwise. Exits 1 on any mismatch.
"""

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
        if checked == 0:
            fail(f"{name}: no opening with a {area} reference")
        if len(failures) == before:
            print(f"ok   {name}: {checked} openings priced at the {area} rank of the same character")


# Items whose LSB base is corrected by the stock part, not the fame part. Empty once it is applied.
STOCK_PENDING = {
    "Amalasanda": {704, 1179, 1182, 1185, 1188, 1191, 1194},
    "Generoit": {4545, 17017, 17860},
}


def main():
    check_fame()
    if failures:
        print(f"{len(failures)} failures")
        return 1
    print("all shop checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

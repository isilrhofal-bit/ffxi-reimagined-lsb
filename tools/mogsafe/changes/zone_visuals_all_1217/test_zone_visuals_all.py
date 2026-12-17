#!/usr/bin/env python3
"""
Checks the zone-in visuals (0x039) that the zone scripts of Al'Taieu (33), Grand Palace of
Hu'Xzoi (34), The Garden of Ru'Hmet (35), Aht Urhgan Whitegate (50), Bhaflau Thickets (52),
Arrapago Reef (54), Mount Zhayolm (61), Alzadaal Undersea Ruins (72), Nyzul Isle (77) and
Caedarva Mire (79) send against every retail zone-in in evidence.jsonl: the visuals, their
order, and their caster (the character, or ids 0).

It uses the harness of ../zone_visuals_1217: decode_visuals.mjs made evidence.jsonl from the
captures, and zone_in_visuals.lua runs each real Zone.lua's zone-in function under luajit (no
server, no database).

    python3 -I tools/mogsafe/changes/zone_visuals_all_1217/test_zone_visuals_all.py
"""

import sys
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(REPO))

from tools.mogsafe.changes.zone_visuals_1217.test_zone_visuals import (  # noqa: E402
    retail_visuals,
    script_visuals,
    zone_ins,
)

AL_TAIEU = 33
HUXZOI = 34
RUHMET = 35
WHITEGATE = 50
BHAFLAU = 52
ARRAPAGO = 54
ZHAYOLM = 61
ALZADAAL = 72
NYZUL = 77
CAEDARVA = 79

SCRIPTS = {
    AL_TAIEU: "scripts/zones/AlTaieu/Zone.lua",
    HUXZOI: "scripts/zones/Grand_Palace_of_HuXzoi/Zone.lua",
    RUHMET: "scripts/zones/The_Garden_of_RuHmet/Zone.lua",
    WHITEGATE: "scripts/zones/Aht_Urhgan_Whitegate/Zone.lua",
    f"{WHITEGATE}:moghouse": "scripts/zones/Aht_Urhgan_Whitegate/Zone.lua",
    BHAFLAU: "scripts/zones/Bhaflau_Thickets/Zone.lua",
    ARRAPAGO: "scripts/zones/Arrapago_Reef/Zone.lua",
    ZHAYOLM: "scripts/zones/Mount_Zhayolm/Zone.lua",
    ALZADAAL: "scripts/zones/Alzadaal_Undersea_Ruins/Zone.lua",
    NYZUL: "scripts/zones/Nyzul_Isle/Zone.lua",
    CAEDARVA: "scripts/zones/Caedarva_Mire/Zone.lua",
}

# 0x00A LoginState inside a Mog House (SAVE_LOGIN_STATE_MYROOM, src/map/packets/s2c/0x00a_login.h).
MOG_HOUSE = 1

# What retail sends at every recorded zone-in (outside a Mog House), in order, and how many
# zone-ins show it. "0" is a visual with caster and target ids 0, "player" one on the character.
RETAIL = {
    AL_TAIEU: ((("on00", "player"),), 209),
    HUXZOI: ((("dtuk", 0), ("door", 0), ("2dor", 0), ("cryq", 0)), 59),
    RUHMET: (
        (("door", 0), ("lst1", 0), ("lst2", 0), ("lst3", 0), ("lop1", 0), ("lpmy", 0), ("clop", 0), ("slp1", 0)),
        132,
    ),
    WHITEGATE: ((("1pb1", 0),), 1584),
    BHAFLAU: ((("1pb1", 0), ("2pb1", 0)), 757),
    ARRAPAGO: ((("1pb1", 0), ("2pb1", 0)), 1774),
    ZHAYOLM: ((("1pb1", 0), ("2pb1", 0)), 922),
    ALZADAAL: ((("1pa1", 0), ("1pb1", 0), ("2pb1", 0)), 639),
    NYZUL: ((), None),
    CAEDARVA: ((("1pb1", 0), ("1pd1", 0), ("2pb1", 0), ("2pc1", 0)), 1620),
}

# Zone-ins outside a Mog House that received no visuals although their capture recorded 0x039
# elsewhere, and whose client finished zoning in (0x00C, 0x05A and the rest follow the 0x00A).
# Every other zone-in of the same entry got them, so what decides this is not known; the scripts
# send the visuals there too. Alzadaal from Bhaflau Remnants (75): the first two exits of
# 2026-10-30 of three characters in one party; later exits of the same characters got them.
NO_VISUALS = {
    ("AP6Zs76V8BSl", 35880),  # Arrapago Reef from The Ashu Talif, 2018-09-25
    ("FhjghXg75qEJ", 1011024),
    ("FhjghXg75qEJ", 1650672),
    ("IidqoRR5WpCe", 724040),
    ("IidqoRR5WpCe", 1314433),
    ("QUPILftS0P3x", 598082),
    ("QUPILftS0P3x", 1228479),
    ("Mj7goJPb_Bs_", 82120),  # Alzadaal Undersea Ruins from Nyzul Isle, 2025-05-02
}


def script_value(found):
    """A script's calls in the form of retail_visuals(): no entity is caster id 0."""
    return tuple((command, 0 if who == "none" else who) for command, who in found)


class ZoneVisualsAll(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = zone_ins(HERE)
        cls.recorded = [row for row in cls.rows if row["capture_0x039"] > 0]
        found = script_visuals(SCRIPTS)
        cls.scripts = {zone: script_value(found.get(zone, ())) for zone in SCRIPTS}

    def outside_mog_house(self, zone):
        return [
            row for row in self.recorded
            if row["zone_id"] == zone and row["login_state"] != MOG_HOUSE
            and (row["capture_id"], row["idx"]) not in NO_VISUALS
        ]

    def test_evidence_counts(self):
        self.assertEqual(len(self.rows), 8023)
        self.assertEqual(len(self.recorded), 7869)
        counts = Counter(row["zone_id"] for row in self.recorded)
        self.assertEqual(
            counts,
            {AL_TAIEU: 209, HUXZOI: 59, RUHMET: 132, WHITEGATE: 1628, BHAFLAU: 757, ARRAPAGO: 1775,
             ZHAYOLM: 922, ALZADAAL: 646, NYZUL: 121, CAEDARVA: 1620},
        )

    def test_unrecorded_captures_hold_no_visuals(self):
        """Zone-ins left out as unrecorded are those of captures without any 0x039."""
        unrecorded = [row for row in self.rows if row["capture_0x039"] == 0]
        self.assertTrue(all(row["visuals"] == [] for row in unrecorded))

    def test_each_zone_as_retail(self):
        for zone, (visuals, count) in RETAIL.items():
            with self.subTest(zone=zone):
                found = Counter(retail_visuals(row) for row in self.outside_mog_house(zone))
                self.assertEqual(set(found), {visuals}, f"zone {zone}: retail zone-ins differ: {found}")
                if count is not None:
                    self.assertEqual(found[visuals], count)
                self.assertEqual(self.scripts[zone], visuals)

    def test_whitegate_mog_house(self):
        mog_house = [row for row in self.recorded if row["login_state"] == MOG_HOUSE]
        self.assertEqual(Counter(row["zone_id"] for row in mog_house), {WHITEGATE: 44})
        self.assertTrue(all(retail_visuals(row) == () for row in mog_house))
        self.assertEqual(self.scripts[f"{WHITEGATE}:moghouse"], ())

    def test_no_visuals_list_is_exact(self):
        empty = {
            (row["capture_id"], row["idx"]) for row in self.recorded
            if row["zone_id"] != NYZUL and row["login_state"] != MOG_HOUSE and retail_visuals(row) == ()
        }
        self.assertEqual(empty, NO_VISUALS)

    def test_nyzul_isle_never(self):
        """No 0x039 at all during any recorded Nyzul Isle visit, not only at zone-in."""
        visits = [row for row in self.recorded if row["zone_id"] == NYZUL]
        self.assertEqual([row["lens_url"] for row in visits if row["visuals"]], [])

    def test_harness_calls_what_the_server_calls(self):
        """
        zone_in_visuals.lua calls onInstanceZoneIn (instance zones only), onZoneIn and
        afterZoneIn, in that order, as the map server does. The fixtures send one visual from each.
        """
        fixtures = HERE / "fixtures"
        found = script_visuals({
            NYZUL: fixtures / "Nyzul_Isle" / "Zone.lua",
            BHAFLAU: fixtures / "Bhaflau_Thickets" / "Zone.lua",
            f"{BHAFLAU}:moghouse": fixtures / "Bhaflau_Thickets" / "Zone.lua",
        })
        self.assertEqual(found[NYZUL], (("ins1", "none"), ("zin1", "none"), ("aft1", "none")))
        self.assertEqual(found[BHAFLAU], (("zin1", "none"), ("aft1", "none")))
        self.assertEqual(found[f"{BHAFLAU}:moghouse"], (("zin1", "none"), ("aft1", "none")))

    def test_ruhmet_never_lop2_lop3_slp2_slp3(self):
        """Retail sends lop2, lop3, slp2 and slp3 in no recorded visit of any of the ten zones."""
        never = {"lop2", "lop3", "slp2", "slp3"}
        ids = {visual["id"] for row in self.recorded for visual in row["visuals"]}
        self.assertEqual(ids & never, set())
        self.assertEqual({command for command, _ in self.scripts[RUHMET]} & never, set())


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""
Offline checks of the key items fished up in Beaucedine Glacier [S] (Songbirds in a Snowstorm)
against every retail cast there in snapshots/. No database: sql/fishing_*.sql are parsed.

What each check proves:
- The spot, bait and minigame checks run the sql rows through Python copies of the formulas in
  fishing_formulas.h, so they prove the rows fit retail, not that the compiled server sends the
  same. The compiled selection and formulas are tested in src/test/tests/fishing_keyitem_tests.cpp.
- The source checks read the C++ and Lua text: that the server knows the catch kind, its message
  and its table packet, and that the quest offers the key items and takes them back.

    python3 -I tools/mogsafe/changes/fishing_keyitems_1217/test_fishing_keyitems.py
"""

import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO))

from tools.mogsafe.snapshot import Change  # noqa: E402
from tools.mogsafe.sql_rows import SqlFile  # noqa: E402

HERE = Path(__file__).resolve().parent
CASTS = Change(HERE).load("casts").records()
MESSAGES = Change(HERE).load("catch_messages").records()

ZONE = 136
GOLIATH_WORM = 17010
WILLOW = 17391
MESSAGE_OFFSET = 7073  # scripts/zones/Beaucedine_Glacier_[S]/IDs.lua FISHING_MESSAGE_OFFSET
KEY_ITEMS = {1181: "lance_fish", 1182: "paladin_lobster", 1183: "scutum_crab"}


def sql(name, table=None):
    return list(SqlFile.from_file(REPO / "sql" / f"{name}.sql").rows(table or name))


AREAS = [a for a in sql("fishing_area") if a["zoneid"] == ZONE]
ROWS = sql("fishing_keyitem")
ROD = next(r for r in sql("fishing_rod") if r["rodid"] == WILLOW)


def area_of(cast):
    """GetFishingArea for cylinders: mogsafe y is LSB z and mogsafe z is LSB height y."""
    for area in sorted(AREAS, key=lambda a: a["areaid"]):
        half = area["bound_height"] // 2
        if abs(cast["z"] - area["center_y"]) > half:
            continue
        dx = cast["x"] - area["center_x"]
        dz = cast["y"] - area["center_z"]
        if dx * dx + dz * dz <= area["bound_radius"] ** 2:
            return area["areaid"]
    return None


def row_of(cast):
    area = area_of(cast)
    return next((r for r in ROWS if r["zoneid"] == ZONE and r["areaid"] == area and r["baitid"] == cast["bait_id"]), None)


def message_after(cast):
    later = [m for m in MESSAGES if m["capture_id"] == cast["capture_id"] and m["idx"] > cast["idx"]]
    return min(later, key=lambda m: m["idx"], default=None)


def delay_or_move(base, bonus):
    return min(base + bonus, 15)


BITES = [c for c in CASTS if c["bait_id"] is not None]


class Spots(unittest.TestCase):
    def test_every_cast_is_in_an_area_and_every_bite_in_its_row(self):
        self.assertEqual(len(CASTS), 11)
        self.assertEqual(len(BITES), 10)
        for cast in CASTS:
            with self.subTest(cast=cast["lens_url"]):
                self.assertIsNotNone(area_of(cast))
        for cast in BITES:
            with self.subTest(cast=cast["lens_url"]):
                self.assertEqual(cast["bait_id"], GOLIATH_WORM)
                self.assertIsNotNone(row_of(cast))

    def test_each_caught_key_item_is_its_spots_row(self):
        caught = [c for c in BITES if c["outcome"] == "caught"]
        self.assertEqual(len(caught), 9)
        for cast in caught:
            message = message_after(cast)
            with self.subTest(cast=cast["lens_url"]):
                self.assertIsNotNone(message)
                self.assertEqual(message["params"][0], row_of(cast)["keyitem"])

    def test_the_three_rows_are_the_quests_key_items(self):
        self.assertEqual(sorted(r["keyitem"] for r in ROWS), sorted(KEY_ITEMS))
        enum = (REPO / "data/enums/key_item.yaml").read_text()
        for ki, name in KEY_ITEMS.items():
            self.assertRegex(enum, rf"\n  {name}:\s+{ki}\n")


class Minigame(unittest.TestCase):
    def test_rows_reproduce_every_retail_minigame(self):
        for cast in BITES:
            row = row_of(cast)
            with self.subTest(cast=cast["lens_url"]):
                self.assertEqual(cast["rod_id"], WILLOW)
                self.assertEqual(cast["hook"], "small fish")
                self.assertEqual(row["size_type"], 0)
                half = (row["skill_level"] + 36) // 2
                self.assertEqual(cast["stamina"] % half, 0)
                self.assertIn(cast["stamina"] // half, range(95, 106))
                damage = row["difficulty"] * ROD["fish_attack"] // 100 * 20
                self.assertEqual(cast["arrow_damage"], damage)
                self.assertEqual(cast["arrow_regen"], damage // 20 * ROD["fish_recovery"] // 100 * 10)
                self.assertEqual(cast["arrow_delay"], delay_or_move(row["base_delay"], ROD["sm_delay_bonus"]))
                self.assertEqual(cast["move_frequency"], delay_or_move(row["base_move"], ROD["sm_move_bonus"]))

    def test_skill_is_the_least_that_fits_the_stamina(self):
        for row in ROWS:
            stamina = [c["stamina"] for c in BITES if row_of(c)["keyitem"] == row["keyitem"]]
            fits = [s for s in range(0, 120) if all(x % ((s + 36) // 2) == 0 and 95 <= x // ((s + 36) // 2) <= 105 for x in stamina)]
            with self.subTest(keyitem=row["keyitem"]):
                self.assertEqual(row["skill_level"], fits[0])


class Server(unittest.TestCase):
    SOURCE = (REPO / "src/map/utils/fishingutils.cpp").read_text()
    HEADER = (REPO / "src/map/utils/fishingutils.h").read_text()
    KEYITEM_H = (REPO / "src/map/utils/fishing_keyitem.h").read_text()

    def test_the_catch_message_is_the_offset_plus_0x59_with_chat_type_4(self):
        offset = int(re.search(r"CatchMessageOffset = (0x[0-9A-Fa-f]+);", self.KEYITEM_H).group(1), 16)
        for message in MESSAGES:
            with self.subTest(message=message["lens_url"]):
                self.assertEqual(MESSAGE_OFFSET + offset, message["message"])
        self.assertIn("CatchMessageType   = 4;", self.KEYITEM_H)
        ids = (REPO / "scripts/zones/Beaucedine_Glacier_[S]/IDs.lua").read_text()
        self.assertRegex(ids, rf"FISHING_MESSAGE_OFFSET\s+= {MESSAGE_OFFSET},")

    def test_hook_reel_in_and_table_packet_handle_the_kind(self):
        self.assertIn("FISHINGCATCHTYPE_KEYITEM      = 9,", self.HEADER)
        self.assertIn("case FISHINGCATCHTYPE_KEYITEM:", self.SOURCE)
        self.assertEqual(self.SOURCE.count("case FISHINGCATCHTYPE_KEYITEM:"), 3)  # regen, hook, reel in
        self.assertIn("CatchKeyItem(PChar, static_cast<xi::KeyItem>(PChar->hookedFish->catchid));", self.SOURCE)
        self.assertIn("pushPacket<GP_SERV_COMMAND_SCENARIOITEM>", self.SOURCE)
        self.assertIn("FROM fishing_keyitem", self.SOURCE)


class Quest(unittest.TestCase):
    SCRIPT = (REPO / "scripts/quests/crystalWar/WOTG_SAN_9_Songbirds_in_a_Snowstorm.lua").read_text()

    def test_the_quest_offers_the_three_while_it_hands_out_worms(self):
        block = self.SCRIPT[self.SCRIPT.index("onFishingCheck = function"):]
        block = block[: block.index("end,\n")]
        self.assertIn("quest:getVar(player, 'Prog') == 3", block)
        for name in KEY_ITEMS.values():
            self.assertIn(f"{{ keyItem = xi.keyItem.{name.upper()} }}", block)

    def test_event_4_takes_the_three_back(self):
        # Retail removes them when event 4 ends: https://lens.sruon.dev/c/BL2awP8BSNmR#packet=135821
        block = self.SCRIPT[self.SCRIPT.index("[4] = function(player, csid, option, npc)"):]
        block = block[: block.index("end,")]
        for name in KEY_ITEMS.values():
            self.assertIn(f"player:delKeyItem(xi.keyItem.{name.upper()})", block)


if __name__ == "__main__":
    unittest.main()

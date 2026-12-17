#!/usr/bin/env python3
"""
Checks songs-1217 against retail captures (snapshots/*.json, queries.toml says what each holds):
the rule src/map/bard_song_rules.h gives CStatusEffectContainer::ApplyBardEffect, and the song
limits LSB gives casters. src/test/tests/bard_song_rules_tests.cpp runs the C++ rule itself; this
file checks that the captures say what that rule follows and that the tree still has it. No test
opens a database connection.

    python3 -I tools/mogsafe/changes/bard_songs_1217/test_bard_songs.py
"""

import json
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]

DAURDABLA = 18571
BLURRED_HARP = 21400
PLAIN_INSTRUMENTS = (17345, 17346, 17356)  # Flute, Siren Flute, Lamia Harp


def snapshot(name):
    data = json.loads((HERE / "snapshots" / f"{name}.json").read_text())
    return [dict(zip(data["columns"], row)) for row in data["rows"]]


def total(rows, **where):
    return sum(row["n"] for row in rows if all(row[key] == value for key, value in where.items()))


class SameSong(unittest.TestCase):
    """A song replaces only the same song: other tiers and other Carol elements stay."""

    def test_carols_of_other_elements_stay(self):
        rows = [row for row in snapshot("family_pairs") if row["pair_kind"] == "same_tier_other_kind" and row["status_id"] == 216]
        stayed = total(rows, first_ended=0)
        ended = total(rows, first_ended=1)
        self.assertGreaterEqual(stayed, 15)
        # Every Carol of another element that left at a landing was the caster's song closest to
        # running out: the limit dropped it, the element did not.
        self.assertEqual(ended, total(rows, first_ended=1, first_was_nearest_expiry=1))
        self.assertGreater(ended, 0)

    def test_other_tiers_stay(self):
        rows = [row for row in snapshot("family_pairs") if row["pair_kind"] == "other_tier" and row["by_player"]]
        self.assertGreater(total(rows, first_ended=0), 5 * total(rows, first_ended=1))
        minuet_v_then_iv = [row for row in rows if (row["first_spell"], row["second_spell"]) == (398, 397)]
        self.assertGreaterEqual(total(minuet_v_then_iv, first_ended=0), 1000)

    def test_no_capture_settles_etude_stats_or_mazurkas(self):
        rows = snapshot("family_pairs")
        etudes = [row for row in rows if row["pair_kind"] == "same_tier_other_kind" and row["status_id"] == 215]
        mazurkas = [row for row in rows if row["status_id"] == 219]
        self.assertEqual((etudes, mazurkas), ([], []))

    def test_same_spell_from_another_caster_is_replaced(self):
        rows = snapshot("other_caster")
        self.assertGreater(total(rows, same_spell=1, first_ended=1), 5 * total(rows, same_spell=1, first_ended=0))
        self.assertGreater(total(rows, same_status=0, first_ended=0), 10 * total(rows, same_status=0, first_ended=1))

    def test_tree_follows_it(self):
        rule = (REPO / "src/map/bard_song_rules.h").read_text()
        self.assertIn("if (existing.statusId != incoming.statusId || existing.tier != incoming.tier)", rule)
        self.assertIn("return existing.subPower % 100 == incoming.subPower % 100;", rule)
        self.assertIn("constexpr uint16 CarolStatusId = 216;", rule)
        status = (REPO / "data/status_effects.yaml").read_text()
        self.assertRegex(status, r"(?m)^  carol:\n    id: 216\n")

        # Carol's subPower is its element (1 to 8) plus AUGMENT_SONG_STAT * 100.
        song = (REPO / "scripts/globals/spells/enhancing_song.lua").read_text()
        self.assertIn(
            "subEffect = pTable[spellId][column.EFFECT_SUB] + (caster:getMod(xi.mod.AUGMENT_SONG_STAT) * 100)", song
        )
        carols = re.findall(r"(?m)^    \[xi\.magic\.spell\.\w+CAROL\w*\s*\] = \{ \d, xi\.effect\.CAROL,\s+xi\.element\.(\w+),", song)
        self.assertEqual(len(carols), 16)
        self.assertEqual(set(carols), {"FIRE", "ICE", "WIND", "EARTH", "THUNDER", "WATER", "LIGHT", "DARK"})


class Limit(unittest.TestCase):
    """At the limit the caster's song closest to running out goes; a recast drops nothing else."""

    def test_drops_the_song_closest_to_running_out(self):
        rows = [row for row in snapshot("song_limit_drops") if row["by_player"] and not row["agree"]]
        nearest = total(rows, dropped_nearest_expiry=1)
        oldest = total(rows, dropped_oldest_cast=1)
        self.assertGreaterEqual(nearest, 1000)
        self.assertLessEqual(oldest, nearest // 100)

    def test_recast_at_the_limit_drops_nothing_else(self):
        rows = [row for row in snapshot("landings") if row["by_player"] and row["recast"] and row["n_on"] == 4]
        self.assertGreater(total(rows, dropped_n=0), 100 * sum(row["n"] for row in rows if row["dropped_n"] > 0))

    def test_tree_follows_it(self):
        rule = (REPO / "src/map/bard_song_rules.h").read_text()
        self.assertIn("if (!nearestEnd || song.endsAt < onTarget[*nearestEnd].endsAt)", rule)
        self.assertIn("if (song.casterId != incoming.casterId)", rule)
        container = (REPO / "src/map/status_effect_container.cpp").read_text()
        body = container[container.index("auto CStatusEffectContainer::ApplyBardEffect") :]
        body = body[: body.index("\n}\n")]
        self.assertNotIn("DelStatusEffectByTier", body)
        self.assertIn("!ExistingStatusEffect->isDeleted()", body)


class SongCount(unittest.TestCase):
    """
    Songs one caster keeps on the recording character, by the range slot at the landing
    (self_cast_range). Bards change instruments while casting, so only the clear cases are checked:
    no instrument 1, a plain instrument 2, Blurred Harp 3, Daurdabla 4. LSB: addBardSong gives 1
    without an instrument and 2 with one, plus MAXIMUM_SONGS_BONUS (Blurred Harp 1, Daurdabla 2).
    """

    def test_no_instrument(self):
        rows = [row for row in snapshot("self_cast_range") if row["range_empty"]]
        self.assertEqual(total(rows, n_on=1, dropped_n=1), 2)
        self.assertEqual(total(rows, n_on=1, dropped_n=0), 0)

    def test_instruments(self):
        for items, limit in ((PLAIN_INSTRUMENTS, 2), ((BLURRED_HARP,), 3), ((DAURDABLA,), 4)):
            for item in items:
                with self.subTest(item=item):
                    rows = [row for row in snapshot("self_cast_range") if row["range_item"] == item]
                    # One below the limit a new song mostly drops nothing; at the limit it drops one.
                    self.assertGreater(total(rows, n_on=limit - 1, dropped_n=0), total(rows, n_on=limit - 1, dropped_n=1))
                    self.assertGreater(total(rows, n_on=limit, dropped_n=1), 0)
                    self.assertEqual([row for row in rows if row["n_on"] > limit], [])

    def test_tree_gives_them(self):
        entity = (REPO / "src/map/lua/lua_base_entity.cpp").read_text()
        self.assertIn("uint8 maxSongs = 2;", entity)
        self.assertIn("maxSongs = 1;", entity)
        self.assertIn("maxSongs += PCaster->getMod(xi::Mod::MAXIMUM_SONGS_BONUS);", entity)
        mods = (REPO / "sql/item_mods.sql").read_text()
        self.assertIn(f"VALUES ({DAURDABLA},453,2);", mods)
        self.assertIn(f"VALUES ({BLURRED_HARP},453,1);", mods)


if __name__ == "__main__":
    unittest.main()

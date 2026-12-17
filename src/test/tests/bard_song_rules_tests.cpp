/*
===========================================================================

  Copyright (c) 2026 LandSandBoat Dev Teams

  This program is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  This program is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  GNU General Public License for more details.

  You should have received a copy of the GNU General Public License
  along with this program.  If not, see http://www.gnu.org/licenses/

===========================================================================
*/

#include "map/bard_song_rules.h"

#include <catch2/catch_test_macros.hpp>

#include <vector>

// CStatusEffectContainer::ApplyBardEffect removes what bardsong::plan names and adds the new song.
// Each case is a retail landing from tools/mogsafe/changes/bard_songs_1217; the songs carry the
// values enhancing_song.lua gives addBardSong (status, tier, subPower, caster id).

namespace
{

constexpr uint32 BardSongBardA = 1001;
constexpr uint32 BardSongBardB = 1002;

constexpr uint16 BardSongMinuet = 198;
constexpr uint16 BardSongMarch  = 214;
constexpr uint16 BardSongEtude  = 215;
constexpr uint16 BardSongCarol  = 216;

// xi.element: FIRE 1, WIND 3, LIGHT 7, DARK 8. xi.mod: STR 8, DEX 9.
constexpr uint16 BardSongFire  = 1;
constexpr uint16 BardSongWind  = 3;
constexpr uint16 BardSongLight = 7;
constexpr uint16 BardSongDark  = 8;

auto bardSong(uint16 statusId, uint16 tier, uint16 subPower, uint32 casterId, int64 endsAt) -> bardsong::Song
{
    return { .statusId = statusId, .tier = tier, .subPower = subPower, .casterId = casterId, .endsAt = endsAt };
}

} // namespace

TEST_CASE("Carols of one tier and other elements stay beside each other", "[bardsong]")
{
    // Dark Carol landing on Wind Carol, both stay:
    // https://lens.sruon.dev/c/p6IHF8f2UA7j#packet=10538 (family_pairs, 440 then 445).
    const std::vector<bardsong::Song> onTarget = { bardSong(BardSongCarol, 1, BardSongWind, BardSongBardA, 100) };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongCarol, 1, BardSongDark, BardSongBardA, 200), 2);

    CHECK(plan.apply);
    CHECK(plan.replaced.empty());
    CHECK_FALSE(plan.dropped.has_value());
}

TEST_CASE("Carol's element ignores the AUGMENT_SONG_STAT hundreds", "[bardsong]")
{
    // Fire Carol +1 stat (subPower 101) sung again plain replaces it; Light Carol +1 does not.
    const std::vector<bardsong::Song> onTarget = {
        bardSong(BardSongCarol, 1, BardSongFire + 100, BardSongBardA, 100),
        bardSong(BardSongCarol, 1, BardSongLight + 100, BardSongBardA, 150),
    };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongCarol, 1, BardSongFire, BardSongBardA, 200), 2);

    CHECK(plan.apply);
    CHECK(plan.replaced == std::vector<std::size_t>{ 0 });
    CHECK_FALSE(plan.dropped.has_value());
}

TEST_CASE("A song sung again at the limit replaces only itself", "[bardsong]")
{
    // landings: a player's song landing with the same spell on and four of the caster's songs on
    // dropped no other song in 869 of 875 landings.
    const std::vector<bardsong::Song> onTarget = {
        bardSong(BardSongMinuet, 5, 0, BardSongBardA, 100), // closest to running out
        bardSong(BardSongMinuet, 4, 0, BardSongBardA, 110),
        bardSong(BardSongMarch, 2, 0, BardSongBardA, 120),
        bardSong(BardSongMarch, 1, 0, BardSongBardA, 130),
    };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongMarch, 2, 0, BardSongBardA, 300), 4);

    CHECK(plan.apply);
    CHECK(plan.replaced == std::vector<std::size_t>{ 2 });
    CHECK_FALSE(plan.dropped.has_value());
}

TEST_CASE("At the limit the caster's song closest to running out goes", "[bardsong]")
{
    // song_limit_drops: in 1448 landings where the caster's first-cast song was not the one closest
    // to running out, the latter went (https://lens.sruon.dev/c/-AVhlHUkeqOS#packet=733).
    const std::vector<bardsong::Song> onTarget = {
        bardSong(BardSongMinuet, 5, 0, BardSongBardA, 500), // cast first, lasts longest
        bardSong(BardSongMinuet, 4, 0, BardSongBardA, 300), // closest to running out
    };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongMarch, 2, 0, BardSongBardA, 900), 2);

    CHECK(plan.apply);
    CHECK(plan.replaced.empty());
    REQUIRE(plan.dropped.has_value());
    CHECK(*plan.dropped == 1);
}

TEST_CASE("The limit drops a Carol of the right element", "[bardsong]")
{
    // No instrument, limit 1: Wind Carol landing drops Fire Carol
    // (https://lens.sruon.dev/c/p6IHF8f2UA7j#packet=10183). Another caster's Fire Carol stays.
    const std::vector<bardsong::Song> onTarget = {
        bardSong(BardSongCarol, 1, BardSongFire, BardSongBardB, 50),
        bardSong(BardSongCarol, 1, BardSongFire, BardSongBardA, 100),
    };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongCarol, 1, BardSongWind, BardSongBardA, 200), 1);

    CHECK(plan.apply);
    CHECK(plan.replaced.empty());
    REQUIRE(plan.dropped.has_value());
    CHECK(*plan.dropped == 1);
}

TEST_CASE("Another caster's songs do not count toward the limit", "[bardsong]")
{
    // other_caster: a song of another status from another caster stayed: 8078 of 8426 pairs between
    // trusts, 526 of 542 and 427 of 432 between a player and a trust.
    const std::vector<bardsong::Song> onTarget = {
        bardSong(BardSongMinuet, 5, 0, BardSongBardB, 100),
        bardSong(BardSongMinuet, 4, 0, BardSongBardB, 110),
    };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongMarch, 2, 0, BardSongBardA, 300), 2);

    CHECK(plan.apply);
    CHECK(plan.replaced.empty());
    CHECK_FALSE(plan.dropped.has_value());
}

TEST_CASE("The same song from another caster is replaced", "[bardsong]")
{
    // other_caster: same spell from another caster, the first ended at the landing in 1117 of 1211
    // pairs between trusts and 80 of 87 between a player and a trust.
    const std::vector<bardsong::Song> onTarget = { bardSong(BardSongMinuet, 5, 0, BardSongBardB, 100) };

    const auto plan = bardsong::plan(onTarget, bardSong(BardSongMinuet, 5, 0, BardSongBardA, 300), 2);

    CHECK(plan.apply);
    CHECK(plan.replaced == std::vector<std::size_t>{ 0 });
    CHECK_FALSE(plan.dropped.has_value());
}

TEST_CASE("Other tiers of one song stay; unsettled Etude stats still replace", "[bardsong]")
{
    // Valor Minuet IV landing beside Valor Minuet V (family_pairs: from one player, both stayed in
    // 1667 landings).
    const std::vector<bardsong::Song> minuets    = { bardSong(BardSongMinuet, 5, 0, BardSongBardA, 100) };
    const auto                        minuetPlan = bardsong::plan(minuets, bardSong(BardSongMinuet, 4, 0, BardSongBardA, 300), 2);
    CHECK(minuetPlan.replaced.empty());

    // Sinewy Etude (STR) and Dextrous Etude (DEX): no capture holds the pair, so LSB keeps
    // treating them as the same song.
    const std::vector<bardsong::Song> etudes    = { bardSong(BardSongEtude, 1, 8, BardSongBardA, 100) };
    const auto                        etudePlan = bardsong::plan(etudes, bardSong(BardSongEtude, 1, 9, BardSongBardA, 300), 2);
    CHECK(etudePlan.replaced == std::vector<std::size_t>{ 0 });
}

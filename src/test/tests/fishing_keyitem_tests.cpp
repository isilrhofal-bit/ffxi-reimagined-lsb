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

// Which key item bites, against what retail did in Beaucedine Glacier [S]
// (tools/mogsafe/changes/fishing_keyitems_1217). fishing_keyitem.h needs no entities and no
// database, so this file builds on its own against Catch2's main.

#include "map/utils/fishing_formulas.h"
#include "map/utils/fishing_keyitem.h"

#include <catch2/catch_test_macros.hpp>

#include <array>
#include <cstdint>
#include <set>

using namespace fishingutils;

namespace
{

constexpr uint16_t BeaucedineGlacierS = 136;
constexpr uint16_t GoliathWorm        = 17010;
constexpr uint16_t LanceFish          = 1181;
constexpr uint16_t PaladinLobster     = 1182;
constexpr uint16_t ScutumCrab         = 1183;

// The rows of sql/fishing_keyitem.sql
constexpr std::array rows = {
    keyitem::Catch{ BeaucedineGlacierS, 1, PaladinLobster, GoliathWorm, 0, 44, 30, 8, 6 },
    keyitem::Catch{ BeaucedineGlacierS, 2, LanceFish, GoliathWorm, 0, 8, 30, 3, 9 },
    keyitem::Catch{ BeaucedineGlacierS, 3, ScutumCrab, GoliathWorm, 0, 84, 25, 13, 14 },
};

constexpr std::array<uint16_t, 3> offered = { LanceFish, PaladinLobster, ScutumCrab };

} // namespace

TEST_CASE("Fishing gives each spot's key item while the quest offers it and the angler lacks it", "[fishing][keyitem]")
{
    const std::set<uint16_t> none;
    const auto               holds = [](const std::set<uint16_t>& held)
    {
        return [&held](const uint16_t keyItem) -> bool
        {
            return held.contains(keyItem);
        };
    };

    // https://lens.sruon.dev/c/BL2awP8BSNmR#packet=129977, #packet=132485 and #packet=135331
    for (const auto& [area, keyItem] : { std::pair<uint8_t, uint16_t>{ 1, PaladinLobster }, { 2, LanceFish }, { 3, ScutumCrab } })
    {
        CAPTURE(area);
        const auto* bite = keyitem::Select(rows, BeaucedineGlacierS, area, GoliathWorm, offered, holds(none));
        REQUIRE(bite != nullptr);
        CHECK(bite->keyItem == keyItem);
    }

    // Held already, another bait, another zone, or no quest offering it: nothing
    const std::set<uint16_t> lobster = { PaladinLobster };
    CHECK(keyitem::Select(rows, BeaucedineGlacierS, 1, GoliathWorm, offered, holds(lobster)) == nullptr);
    CHECK(keyitem::Select(rows, BeaucedineGlacierS, 1, 17000, offered, holds(none)) == nullptr);
    CHECK(keyitem::Select(rows, 126, 1, GoliathWorm, offered, holds(none)) == nullptr);
    CHECK(keyitem::Select(rows, BeaucedineGlacierS, 1, GoliathWorm, std::span<const uint16_t>{}, holds(none)) == nullptr);
}

TEST_CASE("Fishing key item minigames match what retail sent with the Willow Fishing Rod", "[fishing][keyitem]")
{
    // Willow: fish_attack 150, fish_recovery 50, small delay bonus 2, small move bonus 1
    struct Retail
    {
        uint8_t  area;
        uint16_t keyItem;
        int      multiplier;
        uint16_t stamina;
        uint8_t  delay;
        uint8_t  move;
        uint16_t damage;
        uint16_t heal;
    };

    constexpr std::array retail = {
        Retail{ 1, PaladinLobster, 95, 3800, 10, 7, 900, 220 }, // https://lens.sruon.dev/c/BL2awP8BSNmR#packet=129977
        Retail{ 2, LanceFish, 98, 2156, 5, 10, 900, 220 },      // https://lens.sruon.dev/c/BL2awP8BSNmR#packet=132485
        Retail{ 3, ScutumCrab, 103, 6180, 15, 15, 740, 180 },   // https://lens.sruon.dev/c/BL2awP8BSNmR#packet=135331
    };

    for (const auto& [area, keyItem, multiplier, stamina, delay, move, damage, heal] : retail)
    {
        CAPTURE(keyItem);
        const auto* row = keyitem::Select(rows, BeaucedineGlacierS, area, GoliathWorm, offered, [](uint16_t) -> bool
                                          {
                                              return false;
                                          });
        REQUIRE(row != nullptr);
        CHECK(row->keyItem == keyItem);
        CHECK(formula::Stamina(multiplier, row->skill, 1) == stamina);
        CHECK(formula::DelayOrMove(row->baseDelay, 2, 1, false) == delay);
        CHECK(formula::DelayOrMove(row->baseMove, 1, 1, false) == move);
        CHECK(formula::ArrowDamage(row->difficulty, 150) == damage);
        CHECK(formula::ArrowHeal(damage, 50, false) == heal);
    }

    // Skill 0 keeps the regen at 128, as both skill-0 anglers saw: https://lens.sruon.dev/c/BL2awP8BSNmR#packet=129977
    for (const auto& row : rows)
    {
        CHECK(formula::Regen(formula::RegenRod::Other, formula::RegenCatch::KeyItem, false, false, false, 0, row.skill, 100) == 128);
    }
}

TEST_CASE("Fishing key item catch message is the zone offset plus 0x59 with chat type 4", "[fishing][keyitem]")
{
    // Beaucedine Glacier [S] offset 7073 (IDs.lua FISHING_MESSAGE_OFFSET), retail MesNum 7162 | 0x8000
    // https://lens.sruon.dev/c/BL2awP8BSNmR#packet=130080
    CHECK(7073 + keyitem::CatchMessageOffset == 7162);
    CHECK(keyitem::CatchMessageType == 4);

    // The key item table packet (0x055) is the key item's id / 512: table 2 for all three
    CHECK(PaladinLobster >> 9 == 2);
}

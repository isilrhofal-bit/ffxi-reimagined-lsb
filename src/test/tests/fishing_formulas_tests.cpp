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

// The minigame formulas against values retail sent (tools/mogsafe/changes/fishing_server_1216).
// fishing_formulas.h needs no entities and no database, so this file also builds on its own
// against Catch2's main.

#include "common/xirand.h"
#include "map/utils/fishing_formulas.h"

#include <catch2/catch_test_macros.hpp>

#include <array>

using namespace fishingutils::formula;

TEST_CASE("Fishing arrow damage floors before it multiplies by twenty, as retail sends it", "[fishing][formula]")
{
    struct AttackCase
    {
        int      difficulty;
        int      fishAttack;
        uint16_t retail;
    };

    // fishing_fish.difficulty, fishing_rod.fish_attack (+ lgd_bonus_attack for a legendary fish), 0x115 arrow_damage
    constexpr std::array cases = {
        AttackCase{ 16, 110, 340 },  // Moat Carp, Lu Shang's: https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=680803 (LSB sent 352)
        AttackCase{ 18, 110, 380 },  // Arrowwood Log, Lu Shang's: https://lens.sruon.dev/c/6Tvzdhs0XsG-#packet=2221 (LSB sent 396)
        AttackCase{ 18, 100, 360 },  // Arrowwood Log, Ebisu: https://lens.sruon.dev/c/mqVHdOWk_6iI#packet=9508
        AttackCase{ 33, 110, 720 },  // Black Sole, Lu Shang's: https://lens.sruon.dev/c/27QlYjHrNFXC#packet=2227440 (LSB sent 726)
        AttackCase{ 36, 130, 920 },  // Cave Cherax (legendary), Lu Shang's 110 + 20: https://lens.sruon.dev/c/KKLiXl3v0f2N#packet=31828 (LSB sent 936)
        AttackCase{ 48, 150, 1440 }, // Ryugu Titan (legendary), Ebisu 100 + 50: https://lens.sruon.dev/c/8fzunW_b7wEd#packet=8185
        AttackCase{ 48, 130, 1240 }, // Ryugu Titan (legendary), Lu Shang's 110 + 20: https://lens.sruon.dev/c/CZmTEY9EvwyW#packet=3336
    };

    for (const auto& [difficulty, fishAttack, retail] : cases)
    {
        CAPTURE(difficulty, fishAttack);
        CHECK(ArrowDamage(difficulty, fishAttack) == retail);
        CHECK(ArrowDamage(difficulty, fishAttack) % 20 == 0);
    }
}

TEST_CASE("Fishing stamina is a whole multiple of half the skill plus 36", "[fishing][formula]")
{
    // Arrowwood Log, skill 4: retail 1900 to 2100, https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=1163 and #packet=2056
    CHECK(Stamina(95, 4, 1) == 1900);
    CHECK(Stamina(105, 4, 1) == 2100);

    // Malicious Perch, skill 64: retail 5250 = 105 * 50, https://lens.sruon.dev/c/ulSL22sfU5HE#packet=61551
    CHECK(Stamina(105, 64, 1) == 5250);

    // Two fish on the hook add a tenth to the skill: floor(1.1 * 64) = 70, (70 + 36) / 2 = 53
    CHECK(Stamina(100, 64, 2) == 5300);
}

TEST_CASE("Fishing stamina draws every multiplier from 95 to 105, both included", "[fishing][formula]")
{
    // Seeded so every run checks the same draws
    xirand::rng().seed(1);

    std::array<int, StaminaMultiplierMax + 2> seen{};
    for (int draw = 0; draw < 20000; ++draw)
    {
        const int multiplier = RollStaminaMultiplier();
        REQUIRE(multiplier >= StaminaMultiplierMin);
        REQUIRE(multiplier <= StaminaMultiplierMax);
        ++seen[multiplier];
    }

    // Retail sent 105 in 1,654 of 18,185 single catches (tools/mogsafe/changes/fishing_server_1216)
    for (int multiplier = StaminaMultiplierMin; multiplier <= StaminaMultiplierMax; ++multiplier)
    {
        CAPTURE(multiplier);
        CHECK(seen[multiplier] > 20000 / 11 / 2);
    }
    CHECK(seen[StaminaMultiplierMax + 1] == 0);
}

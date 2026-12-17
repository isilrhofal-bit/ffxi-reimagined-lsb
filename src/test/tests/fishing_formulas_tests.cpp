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
}

TEST_CASE("Fishing stamina of several fish scales the half, not the skill", "[fishing][formula]")
{
    // Icefish, skill 49, half 42: two fish 46, three fish 50 (LSB scaled the skill: halves 44 and 47)
    CHECK(Stamina(95, 49, 1) == 3990);  // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=21894
    CHECK(Stamina(95, 49, 2) == 4370);  // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=11005
    CHECK(Stamina(95, 49, 3) == 4750);  // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=104060
    CHECK(Stamina(105, 49, 3) == 5250); // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=45221

    // Bastore Sardine, skill 9, half 22: two fish 24, three fish 26
    CHECK(Stamina(95, 9, 1) == 2090); // https://lens.sruon.dev/c/UCZKQcVOSisj#packet=110723
    CHECK(Stamina(96, 9, 2) == 2304); // https://lens.sruon.dev/c/Y-1GH1WUk9gt#packet=2400
    CHECK(Stamina(95, 9, 3) == 2470); // https://lens.sruon.dev/c/Y-1GH1WUk9gt#packet=3015
}

TEST_CASE("Fishing arrow delay and move scale the base plus the rod bonus by the fish count", "[fishing][formula]")
{
    // Lu Shang's small bonuses: delay 2, move 1. Icefish base 3 / 9
    CHECK(DelayOrMove(3, 2, 1, false) == 5);  // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=10055
    CHECK(DelayOrMove(9, 1, 1, false) == 10); // same cast
    CHECK(DelayOrMove(3, 2, 2, false) == 5);  // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=105558
    CHECK(DelayOrMove(9, 1, 2, false) == 11); // same cast (LSB scaled the base: 10)
    CHECK(DelayOrMove(3, 2, 3, false) == 6);  // https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=100593 (LSB 5)
    CHECK(DelayOrMove(9, 1, 3, false) == 12); // same cast (LSB 11)

    // Yellow Globe base 8 / 8: the move of two fish stays 9, floor(9 * 1.1)
    CHECK(DelayOrMove(8, 2, 2, false) == 11); // https://lens.sruon.dev/c/Y-1GH1WUk9gt#packet=1905
    CHECK(DelayOrMove(8, 1, 2, false) == 9);  // same cast (LSB 10)
    CHECK(DelayOrMove(8, 2, 3, false) == 12); // https://lens.sruon.dev/c/Y-1GH1WUk9gt#packet=1167
    CHECK(DelayOrMove(8, 1, 3, false) == 10); // same cast (LSB 11)

    // Penguin Ring: Ryugu Titan, Lu Shang's large delay bonus 1, base 1
    CHECK(DelayOrMove(1, 1, 1, false) == 2); // https://lens.sruon.dev/c/CZmTEY9EvwyW#packet=3336
    CHECK(DelayOrMove(1, 1, 1, true) == 4);  // https://lens.sruon.dev/c/H2G-Iome5ktw#packet=9137

    // At most 15
    CHECK(DelayOrMove(15, 0, 1, false) == 15);
    CHECK(DelayOrMove(14, 1, 3, true) == 15);
}

TEST_CASE("Fishing wrong-arrow heal uses the legendary recovery and seven steps with a keen sense", "[fishing][formula]")
{
    struct HealCase
    {
        int      arrowDamage;
        int      recovery;
        bool     keenSense;
        uint16_t retail;
    };

    // 0x115 arrow_damage, the rod's fish_recovery or lgd_recovery, angler_sense 2 or 3, 0x115 arrow_regen
    constexpr std::array cases = {
        HealCase{ 340, 100, false, 170 }, // Moat Carp, Lu Shang's fish_recovery 100: https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=680803
        HealCase{ 660, 100, false, 330 }, // Nebimonite, Lu Shang's: https://lens.sruon.dev/c/1c23RxUkI85v#packet=317830
        HealCase{ 660, 100, true, 231 },  // Nebimonite, keen sense: https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=23269
        HealCase{ 820, 100, true, 287 },  // Icefish, keen sense: https://lens.sruon.dev/c/8KUeqVe676uX#packet=166166
        HealCase{ 1240, 80, false, 490 }, // Ryugu Titan (legendary), Lu Shang's lgd_recovery 80: https://lens.sruon.dev/c/CZmTEY9EvwyW#packet=3336 (LSB 620)
        HealCase{ 1440, 75, false, 540 }, // Ryugu Titan, Ebisu lgd_recovery 75: https://lens.sruon.dev/c/8fzunW_b7wEd#packet=8185 (LSB 360)
        HealCase{ 1440, 75, true, 378 },  // Ryugu Titan, Ebisu, keen sense: https://lens.sruon.dev/c/_ITMADQhXWTQ#packet=3500 (LSB 252)
        HealCase{ 660, 75, false, 240 },  // Armored Pisces, Ebisu: https://lens.sruon.dev/c/tcWQw-v3w-Mk#packet=10078
        HealCase{ 660, 75, true, 168 },   // Armored Pisces, Ebisu, keen sense: https://lens.sruon.dev/c/tcWQw-v3w-Mk#packet=105649
        HealCase{ 560, 80, false, 220 },  // Armored Pisces, Lu Shang's: https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=59784
    };

    for (const auto& [arrowDamage, recovery, keenSense, retail] : cases)
    {
        CAPTURE(arrowDamage, recovery, keenSense);
        CHECK(ArrowHeal(arrowDamage, recovery, keenSense) == retail);
    }

    // Integers: the float formula gave 116 * 10 for 3600 and 65 (180 * 0.65f rounds below 117)
    CHECK(ArrowHeal(3600, 65, false) == 1170);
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

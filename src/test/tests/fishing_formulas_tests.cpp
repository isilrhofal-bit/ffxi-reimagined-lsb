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
#include "fishing_regen_minigames.h"
#include "map/utils/fishing_formulas.h"

#include <catch2/catch_test_macros.hpp>

#include <array>
#include <cstdlib>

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

TEST_CASE("Fishing regen follows the angler's skill against the catch's as retail sends it", "[fishing][formula]")
{
    struct RegenCase
    {
        RegenRod   rod;
        RegenCatch kind;
        bool       large;
        int        fishingSkill; // the angler's, from the capture's 0x062
        int        catchSkill;   // fishing_fish.skill_level or fishing_mob.level
        int        multiplier;   // the minigame's stamina / ((catchSkill + 36) / 2)
        uint8_t    retail;       // 0x115 regen
    };

    // The formula this replaces drained too little at high skill: 66 for the Lu Shang's item at
    // skill 102 (retail 36), and 117 for the fish at skill 45 (retail 121).
    constexpr std::array cases = {
        RegenCase{ RegenRod::LuShang, RegenCatch::Item, false, 0, 3, 101, 128 },   // https://lens.sruon.dev/c/NZlAAFDTRYzV#packet=4404
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 5, 33, 101, 129 },  // https://lens.sruon.dev/c/6vLqb7dY4eZj#packet=2760
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 20, 56, 95, 130 },  // https://lens.sruon.dev/c/7LYsw5hgB8f3#packet=2549
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 47, 86, 104, 131 }, // https://lens.sruon.dev/c/Kq66UIblcT4k#packet=1457
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 45, 18, 102, 121 }, // https://lens.sruon.dev/c/MMTvdVvY-jYR#packet=828
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 67, 46, 99, 124 },  // https://lens.sruon.dev/c/wdW_doesiT9S#packet=851
        RegenCase{ RegenRod::LuShang, RegenCatch::Item, false, 70, 5, 98, 90 },    // Lu Shang's +1: https://lens.sruon.dev/c/JJ980EyigfBP#packet=32965
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, true, 70, 73, 103, 129 },  // https://lens.sruon.dev/c/JJ980EyigfBP#packet=7637
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 94, 1, 101, 49 },   // https://lens.sruon.dev/c/9DoEz0lKARPP#packet=5286
        RegenCase{ RegenRod::LuShang, RegenCatch::Monster, true, 95, 10, 99, 48 }, // https://lens.sruon.dev/c/f2EaO8GT1izl#packet=12620
        RegenCase{ RegenRod::LuShang, RegenCatch::Item, false, 102, 4, 99, 36 },   // https://lens.sruon.dev/c/ulSL22sfU5HE#packet=15145
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 102, 18, 95, 40 },  // https://lens.sruon.dev/c/ulSL22sfU5HE#packet=14383
        RegenCase{ RegenRod::LuShang, RegenCatch::Fish, false, 110, 27, 95, 31 },  // https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=23269
        RegenCase{ RegenRod::Ebisu, RegenCatch::Item, false, 110, 1, 98, 7 },      // https://lens.sruon.dev/c/dJM9lPKrUYAV#packet=3552
        RegenCase{ RegenRod::Ebisu, RegenCatch::Monster, true, 110, 10, 104, 0 },  // https://lens.sruon.dev/c/ht34Gep1b7uL#packet=22227
        RegenCase{ RegenRod::Ebisu, RegenCatch::Fish, true, 110, 71, 95, 84 },     // https://lens.sruon.dev/c/_ITMADQhXWTQ#packet=9397
        RegenCase{ RegenRod::Other, RegenCatch::Item, false, 15, 1, 101, 128 },    // Halcyon: https://lens.sruon.dev/c/o50gbmyTs8Zm#packet=2160
    };

    for (const auto& [rod, kind, large, fishingSkill, catchSkill, multiplier, retail] : cases)
    {
        CAPTURE(fishingSkill, catchSkill, multiplier, large);
        CHECK(Regen(rod, kind, large, false, fishingSkill, catchSkill, multiplier) == retail);
    }
}

TEST_CASE("Fishing regen drains a stronger fish multiplier more, as it does the stamina", "[fishing][formula]")
{
    // Cobalt Jellyfish (skill 5) at skill 110 with Lu Shang's: multiplier 95 gave 31, 105 gave 20
    // https://lens.sruon.dev/c/4zACXyjaJ8_y (tools/mogsafe/changes/fishing_regen_1217, casts)
    CHECK(Regen(RegenRod::LuShang, RegenCatch::Item, false, false, 110, 5, 95) > Regen(RegenRod::LuShang, RegenCatch::Item, false, false, 110, 5, 105));
}

TEST_CASE("Fishing regen gains only for fish and monsters far above the angler", "[fishing][formula]")
{
    // Fish: Lu Shang's at skill 47 against skill 86 sent 131, 3 above the base
    // (https://lens.sruon.dev/c/Kq66UIblcT4k#packet=1457, also in the table above).
    CHECK(Regen(RegenRod::LuShang, RegenCatch::Fish, false, false, 47, 86, 104) == 131);

    // Monster: Cyclopean Conch (level 50) at skill 21 with the Halcyon Rod sent 130, 1 above the
    // base of 129 (https://lens.sruon.dev/c/RD5rfcrMlz2-#packet=10691); Harajnite (level 50) at
    // skill 0 with Lu Shang's sent 134, 8 above the base of 126, where the formula gives 132
    // (https://lens.sruon.dev/c/E0BQ3eH0kLo6#packet=6567).
    CHECK(Regen(RegenRod::Other, RegenCatch::Monster, true, false, 21, 50, 103) == 130);
    CHECK(Regen(RegenRod::LuShang, RegenCatch::Monster, true, false, 0, 50, 95) == 132);

    // Item: no retail item minigame has its skill more than 23 above the angler's, so retail does
    // not show whether items gain. The closest, skill 20 at skill 0 with the Yew Fishing Rod, sent
    // the base (https://lens.sruon.dev/c/xlQpC7Mz3Y_F#packet=5256). Items keep LSB's rule of no
    // gain: an item of skill 60 at skill 0 stays at the base, where a fish would gain 8.
    CHECK(Regen(RegenRod::Other, RegenCatch::Item, false, false, 0, 20, 97) == 128);
    CHECK(Regen(RegenRod::Other, RegenCatch::Item, false, false, 0, 60, 100) == 128);
    CHECK(Regen(RegenRod::Other, RegenCatch::Fish, false, false, 0, 60, 100) == 136);

    // Key item: both retail anglers at skill 0 saw 128 for a key item of skill 84
    // (https://lens.sruon.dev/c/BL2awP8BSNmR#packet=135331).
    CHECK(Regen(RegenRod::Other, RegenCatch::KeyItem, false, false, 0, 84, 100) == 128);
}

TEST_CASE("Fishing regen drains notorious monsters as it does other catches", "[fishing][formula]")
{
    struct NotoriousCase
    {
        RegenRod rod;
        int      fishingSkill;
        int      level;      // fishing_mob.level
        int      multiplier; // the 0x115 stamina over the monster's divisor (Kraken 18, Lancet Jagil 24, Gugru Orobon 60)
        int      retail;     // 0x115 regen
    };

    // Every retail minigame of a notorious monster whose angler skill is known. LSB gave all of
    // them the base (129, or 126 with Lu Shang's and 125 with Ebisu) and no skill change.
    constexpr std::array cases = {
        NotoriousCase{ RegenRod::LuShang, 95, 10, 97, 52 },  // Kraken: https://lens.sruon.dev/c/f2EaO8GT1izl#packet=13367
        NotoriousCase{ RegenRod::LuShang, 0, 10, 101, 128 }, // Kraken: https://lens.sruon.dev/c/zPzqP3_Ny7Ex#packet=3663
        NotoriousCase{ RegenRod::LuShang, 95, 60, 102, 18 }, // Lancet Jagil: https://lens.sruon.dev/c/l-xtRmcy_9Vx#packet=24536
        NotoriousCase{ RegenRod::Other, 5, 60, 100, 128 },   // Lancet Jagil, Yew Fishing Rod: https://lens.sruon.dev/c/Vwi1APg4-BdR#packet=3086
        NotoriousCase{ RegenRod::LuShang, 110, 40, 101, 0 }, // Gugru Orobon: https://lens.sruon.dev/c/2JxWpiRxmIll#packet=38823
        NotoriousCase{ RegenRod::Ebisu, 110, 40, 99, 0 },    // Gugru Orobon: https://lens.sruon.dev/c/D5Gja4T9LVsP#packet=3704
        NotoriousCase{ RegenRod::Ebisu, 110, 40, 97, 0 },    // Gugru Orobon 16969734: https://lens.sruon.dev/c/D5Gja4T9LVsP#packet=10381
        NotoriousCase{ RegenRod::LuShang, 110, 50, 104, 0 }, // Southern Piranu, 6240 = 60 * 104 = 65 * 96: https://lens.sruon.dev/c/2JxWpiRxmIll#packet=43435
        NotoriousCase{ RegenRod::LuShang, 110, 50, 96, 0 },  // the same cast with the other multiplier
        NotoriousCase{ RegenRod::LuShang, 0, 50, 95, 134 },  // Harajnite: https://lens.sruon.dev/c/E0BQ3eH0kLo6#packet=6567
        NotoriousCase{ RegenRod::LuShang, 0, 50, 102, 135 }, // Cyclopean Conch: https://lens.sruon.dev/c/l2JhTQHtDGog#packet=13752
        NotoriousCase{ RegenRod::Other, 21, 50, 103, 130 },  // Cyclopean Conch, Halcyon Rod: https://lens.sruon.dev/c/RD5rfcrMlz2-#packet=10691
    };

    int errorNow  = 0;
    int errorBase = 0;
    for (const auto& [rod, fishingSkill, level, multiplier, retail] : cases)
    {
        const int now  = Regen(rod, RegenCatch::Monster, true, false, fishingSkill, level, multiplier);
        const int base = Regen(rod, RegenCatch::Monster, true, false, 0, 0, multiplier);
        CAPTURE(fishingSkill, level, multiplier, retail, now, base);
        errorNow += std::abs(now - retail);
        errorBase += std::abs(base - retail);

        // Every drain retail sent is a drain here: the angler far above the monster loses regen.
        // (Lancet Jagil with the Yew Fishing Rod sent 128 where the base is 129: not a drain.)
        if (retail < base - 2)
        {
            CHECK(now < base);
        }
    }

    // Kraken at skill 95 matches within 2. Lancet Jagil, Gugru Orobon and Southern Piranu drain
    // further in retail (18 and 0) than the formula fitted to other catches gives (101, 43, 30
    // and 57 to 62), and Lancet Jagil at skill 5 sent 128 where the formula gains to 136. Over
    // these 12 the formula is off by 324 in all, the base LSB sent by 831.
    CHECK(std::abs(Regen(RegenRod::LuShang, RegenCatch::Monster, true, false, 95, 10, 97) - 52) <= 2);
    CAPTURE(errorNow, errorBase);
    CHECK(errorNow * 2 < errorBase);
}

TEST_CASE("Fishing regen fits the retail minigames as fishing_formulas.h states", "[fishing][formula]")
{
    // The set of tools/mogsafe/changes/fishing_regen_1217 (its test checks this header against the
    // snapshots). This runs the compiled formula; there is no second copy of it.
    int games       = 0;
    int exact       = 0;
    int withinTwo   = 0;
    int drains      = 0;
    int drainsTwo   = 0;
    int monsters    = 0;
    int monstersTwo = 0;
    for (const auto& game : test::RegenMinigames)
    {
        const auto regen = Regen(static_cast<RegenRod>(game.rod), static_cast<RegenCatch>(game.kind), game.large != 0, game.legendary != 0, game.skill, game.catchSkill, game.multiplier);
        const int  error = std::abs(regen - game.retail);
        const bool close = error <= 2;

        games += game.count;
        exact += game.count * static_cast<int>(error == 0);
        withinTwo += game.count * static_cast<int>(close);
        if (game.skill - game.catchSkill > RegenDrainThreshold)
        {
            drains += game.count;
            drainsTwo += game.count * static_cast<int>(close);
        }

        if (static_cast<RegenCatch>(game.kind) == RegenCatch::Monster)
        {
            monsters += game.count;
            monstersTwo += game.count * static_cast<int>(close);
        }
    }

    WARN("regen fit of the compiled formula: " << games << " minigames, " << exact << " exact, " << withinTwo << " within 2; " << drains << " drain cases, " << drainsTwo << " within 2; " << monsters << " monster minigames, " << monstersTwo << " within 2");

    REQUIRE(games == 7353);
    CHECK(exact * 100 >= games * 84);
    CHECK(withinTwo * 100 >= games * 93);
    CHECK(drainsTwo * 100 >= drains * 60);
}

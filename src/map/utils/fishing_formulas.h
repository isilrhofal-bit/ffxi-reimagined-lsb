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

#pragma once

// The minigame (0x115) stamina and arrow damage, without entities or the database, so that
// src/test/tests/fishing_formulas_tests.cpp can check them against retail captures.
// Retail evidence: tools/mogsafe/changes/fishing_server_1216 and fishing_data_1217.

#include "common/xirand.h"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace fishingutils::formula
{

// Retail sends every stamina multiplier from 95 to 105, both included: 18,185 single catches
// of 121 fish hold each of the eleven about equally often, 105 in 1,654 of them.
constexpr int StaminaMultiplierMin = 95;
constexpr int StaminaMultiplierMax = 105;

// GetRandomNumber's integer overload excludes its upper bound, hence the + 1
[[nodiscard]] inline auto RollStaminaMultiplier() -> int
{
    return xirand::GetRandomNumber(StaminaMultiplierMin, StaminaMultiplierMax + 1);
}

// Each extra fish on the hook adds a tenth to a minigame value: retail multiplies the finished
// value and floors, floor(value * (9 + count) / 10). Icefish (skill 49) has stamina half 42, 46
// and 50 for one, two and three fish; Bastore Sardine (skill 9) 22, 24 and 26 (1,063 multi-fish
// catches in tools/mogsafe/changes/fishing_data_1217). The same holds for the arrow delay and the
// move frequency, rod bonus included.
[[nodiscard]] constexpr auto CountScaled(int value, uint8_t count) -> int
{
    return value * (9 + count) / 10;
}

// The fish's HP: multiplier * ((skill + 36) / 2), integer division, so every retail stamina of a
// single fish is a whole multiple of (skill + 36) / 2. Extra fish scale that half (CountScaled).
[[nodiscard]] inline auto Stamina(int multiplier, int skill, uint8_t count) -> uint16_t
{
    return static_cast<uint16_t>(multiplier * CountScaled((skill + 36) / 2, count));
}

// Arrow delay and move frequency: the catch's base value plus the rod's bonus for its size, scaled
// by the number of fish, then the Penguin Ring's 2, at most 15.
constexpr int ArrowDelayMoveMax = 15;
constexpr int PenguinRingBonus  = 2;

[[nodiscard]] constexpr auto DelayOrMove(int base, int rodBonus, uint8_t count, bool penguinRing) -> uint8_t
{
    int value = CountScaled(base + rodBonus, count);
    if (penguinRing)
    {
        value += PenguinRingBonus;
    }

    return static_cast<uint8_t>(std::min(value, ArrowDelayMoveMax));
}

// The damage of a right arrow: retail floors difficulty * attack / 100 before it multiplies by 20,
// so the damage is always a multiple of 20. fishAttack includes the rod's legendary bonus.
[[nodiscard]] constexpr auto ArrowDamage(int difficulty, int fishAttack) -> uint16_t
{
    return static_cast<uint16_t>(difficulty * fishAttack / 100 * 20);
}

// What a wrong arrow heals: floor(arrow damage / 20 * recovery / 100) times 10, or times 7 when a
// keen angler's sense named the catch (angler_sense 2 or 3). recovery is the rod's fish_recovery,
// or its lgd_recovery on a legendary catch (Lu Shang's 80, Ebisu 75). Every retail minigame with a
// known rod fits this (tools/mogsafe/changes/fishing_data_1217).
constexpr int HealStep          = 10;
constexpr int KeenSenseHealStep = 7;

[[nodiscard]] constexpr auto ArrowHeal(int arrowDamage, int recovery, bool keenSense) -> uint16_t
{
    const int steps = arrowDamage / 20 * recovery / 100;
    if (keenSense)
    {
        return static_cast<uint16_t>(steps * KeenSenseHealStep);
    }

    return static_cast<uint16_t>(steps * HealStep);
}

// How the angler's skill against the catch's moves the fish's stamina regeneration (0x115 regen,
// 128 when the two are close). Fitted to the 7,353 retail minigames whose angler skill is known
// from the capture's 0x062 (tools/mogsafe/changes/fishing_regen_1217): Regen matches 84 percent
// exactly and 93 percent within 2, where the formula this replaces matched 77 and 83 percent.
// Where the angler is more than 16 above the catch (1,075 minigames) 62 percent fit within 2,
// against 7. src/test/tests/fishing_formulas_tests.cpp runs this compiled Regen over that set.
// - Drain: when the angler is more than 16 above the catch, regen falls by
//   (gap - 16) * fishingSkill / 72, the gap counted up to 81 percent of fishingSkill, and scaled by
//   the fish's stamina multiplier like its stamina. At skill 95 everything at skill 18 and below
//   drains alike (about 80), at skill 110 about 112.
// - Gain: when the catch is more than 23 above the angler, regen rises by 23 percent of the excess.
constexpr int RegenDrainThreshold  = 16;
constexpr int RegenDrainGapPercent = 81;
constexpr int RegenDrainDivisor    = 72;
constexpr int RegenGainThreshold   = 23;
constexpr int RegenGainPercent     = 23;
constexpr int EbisuRegenSkillBonus = 6; // Ebisu drains as if the angler had 6 more skill (174 minigames, a loose fit)

[[nodiscard]] constexpr auto RegenSkillChange(int fishingSkill, int catchSkill, int staminaMultiplier) -> int
{
    const int gap = std::min(fishingSkill - catchSkill, fishingSkill * RegenDrainGapPercent / 100);
    if (gap > RegenDrainThreshold)
    {
        return -((gap - RegenDrainThreshold) * fishingSkill * staminaMultiplier / (RegenDrainDivisor * 100));
    }

    const int excess = catchSkill - fishingSkill - RegenGainThreshold;
    if (excess > 0)
    {
        return excess * RegenGainPercent / 100;
    }

    return 0;
}

enum class RegenRod : uint8_t
{
    Other,
    LuShang, // Lu Shang's Fishing Rod and its +1
    Ebisu,   // Ebisu Fishing Rod and its +1
};

enum class RegenCatch : uint8_t
{
    Fish,
    Item,
    Monster,
    KeyItem,
    Chest,
};

// The whole 0x115 regen. The base, the large-catch point and the legendary-rod adjustments are
// LSB's and agree with retail where the captures show them (128 for a small catch near the
// angler's skill, 129 for a large one with any rod but Ebisu); the skill change is
// RegenSkillChange, applied to notorious monsters as well (retail drains them: Kraken at skill 95
// with Lu Shang's sent 52, https://lens.sruon.dev/c/f2EaO8GT1izl#packet=13367). A chest keeps
// LSB's rule: it loses a fifth of the skill difference.
[[nodiscard]] constexpr auto Regen(RegenRod rod, RegenCatch kind, bool large, bool legendaryCatch, int fishingSkill, int catchSkill, int staminaMultiplier) -> uint8_t
{
    constexpr int RegenBase = 128;
    constexpr int RegenMax  = 182;

    int regen = RegenBase;

    if (large && rod != RegenRod::Ebisu)
    {
        regen += 1;
    }

    if (rod != RegenRod::Other)
    {
        if (legendaryCatch && rod == RegenRod::LuShang)
        {
            regen -= 1;
        }
        else if (legendaryCatch)
        {
            regen -= 2;
        }

        if (kind == RegenCatch::Monster)
        {
            regen -= 3;
        }
    }

    if (kind == RegenCatch::Chest)
    {
        if (fishingSkill > catchSkill)
        {
            regen -= (fishingSkill - catchSkill) / 5;
        }
    }
    else
    {
        const int skill = [&]
        {
            if (rod == RegenRod::Ebisu)
            {
                return fishingSkill + EbisuRegenSkillBonus;
            }

            return fishingSkill;
        }();

        const int change = RegenSkillChange(skill, catchSkill, staminaMultiplier);

        // Only fish and monsters gain. Monsters: all 4 retail monster minigames with the level more
        // than 23 above the angler gained (Lu Shang's, skill 5 against level 30: 128 where the base
        // is 126, https://lens.sruon.dev/c/53DI8if-AnhU#packet=9893). Items: no retail item
        // minigame has its skill more than 23 above the angler, so items keep LSB's rule of no
        // gain. Key items: both retail anglers at skill 0 saw 128 for key items of skill 8, 44 and
        // 84 (https://lens.sruon.dev/c/BL2awP8BSNmR#packet=135331). The drain of the one angler at
        // skill 96 does not fit the formula (0, 28 and 0 where it gives 80, 46 and 128,
        // https://lens.sruon.dev/c/FhjghXg75qEJ#packet=6308025); three casts do not settle it.
        const bool gains = kind == RegenCatch::Fish || kind == RegenCatch::Monster;
        if (gains)
        {
            regen += change;
        }
        else
        {
            regen += std::min(change, 0);
        }
    }

    return static_cast<uint8_t>(std::clamp(regen, 0, RegenMax));
}

} // namespace fishingutils::formula

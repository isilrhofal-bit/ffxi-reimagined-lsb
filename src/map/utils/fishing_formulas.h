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

} // namespace fishingutils::formula

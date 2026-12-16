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
// Retail evidence: tools/mogsafe/changes/fishing_server_1216.

#include "common/xirand.h"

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

// The fish's HP: multiplier * ((skill + 36) / 2), integer division, so every retail stamina is a
// whole multiple of (skill + 36) / 2. Each extra fish on the hook adds a tenth to the skill.
[[nodiscard]] inline auto Stamina(int multiplier, int skill, uint8_t count) -> uint16_t
{
    const float countMultiplier = 1.0f + (0.1f * (count - 1));
    const int   modSkill        = static_cast<int>(std::floor(countMultiplier * skill));

    return static_cast<uint16_t>(multiplier * ((modSkill + 36) / 2));
}

// The damage of a right arrow: retail floors difficulty * attack / 100 before it multiplies by 20,
// so the damage is always a multiple of 20. fishAttack includes the rod's legendary bonus.
[[nodiscard]] constexpr auto ArrowDamage(int difficulty, int fishAttack) -> uint16_t
{
    return static_cast<uint16_t>(difficulty * fishAttack / 100 * 20);
}

} // namespace fishingutils::formula

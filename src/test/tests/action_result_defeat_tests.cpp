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

// action_t::recordDefeat against what retail sends in result.info
// (tools/mogsafe/changes/action_result_fields_1217). It needs no entities and no database:
// built on its own against Catch2's main and src/map/action/action.cpp, with stand-ins for the
// two CBattleEntity members that action.cpp's recordDamage calls.

#include "map/action/action.h"

#include <catch2/catch_test_macros.hpp>

namespace
{

auto resultOf(const ActionCategory category, const ActionInfo before, const bool targetWasAlive, const bool targetIsDead) -> ActionInfo
{
    action_t action{ .actiontype = category };
    auto&    result = action.addTarget(1).addResult();
    result.info     = before;
    action.recordDefeat(result, targetWasAlive, targetIsDead);
    return result.info;
}

} // namespace

TEST_CASE("A spell or job ability whose result defeats its target sets the defeated bit", "[action][info]")
{
    // Retail: spell damage (category 4, messages 2, 252, 264) and Quick Draw or Chi Blast
    // (category 6, message 110) carry info bit 1 on the result that defeated the mob.
    for (const auto category : { ActionCategory::MagicFinish, ActionCategory::AbilityFinish, ActionCategory::SkillFinish, ActionCategory::MobSkillFinish, ActionCategory::PetSkillFinish })
    {
        CHECK(resultOf(category, ActionInfo::None, true, true) == ActionInfo::Defeated);
        CHECK(resultOf(category, ActionInfo::CriticalHit, true, true) == (ActionInfo::CriticalHit | ActionInfo::Defeated));
    }
}

TEST_CASE("A result that leaves its target alive, or reaches one already dead, does not", "[action][info]")
{
    CHECK(resultOf(ActionCategory::MagicFinish, ActionInfo::None, true, false) == ActionInfo::None);
    // A Raise reaches a dead target: its result did not defeat it.
    CHECK(resultOf(ActionCategory::MagicFinish, ActionInfo::None, false, true) == ActionInfo::None);
    CHECK(resultOf(ActionCategory::AbilityFinish, ActionInfo::None, false, true) == ActionInfo::None);
}

TEST_CASE("Dancer and Rune Fencer results keep their animation or rune element", "[action][info]")
{
    // Retail: Lunge (category 15) keeps info 2, 4, 10 or 16 when its target dies; Violent
    // Flourish (category 14) keeps 3.
    CHECK(resultOf(ActionCategory::RuneFencer, static_cast<ActionInfo>(2), true, true) == static_cast<ActionInfo>(2));
    CHECK(resultOf(ActionCategory::RuneFencer, static_cast<ActionInfo>(10), true, true) == static_cast<ActionInfo>(10));
    CHECK(resultOf(ActionCategory::Dancer, static_cast<ActionInfo>(6), true, true) == static_cast<ActionInfo>(6));
}

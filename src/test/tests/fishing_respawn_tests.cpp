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

// fishing_respawn.h needs no entities, settings or database, so this file also builds on its own
// against Catch2's main. CMobEntity::Die and OnDespawn call RespawnCooldown::start.

#include "map/utils/fishing_respawn.h"

#include <catch2/catch_test_macros.hpp>

#include <chrono>

using namespace std::chrono_literals;

TEST_CASE("A fished NM starts its respawn cooldown once, on the first death or despawn", "[fishing]")
{
    const auto landed = timer::time_point{} + 1h;

    auto cooldown = fishingutils::RespawnCooldown{};
    CHECK(cooldown.isReady(landed));

    cooldown.arm(10min);
    CHECK(cooldown.armed() == 10min);
    // Armed is not started: the NM is still out
    CHECK(cooldown.isReady(landed));

    cooldown.start(landed + 1min);
    CHECK(cooldown.readyAt() == landed + 11min);
    CHECK(cooldown.armed() == timer::duration::zero());
    CHECK_FALSE(cooldown.isReady(landed + 11min - 1s));
    CHECK(cooldown.isReady(landed + 11min));

    // A despawn after the death leaves the wait as it is
    cooldown.start(landed + 5min);
    CHECK(cooldown.readyAt() == landed + 11min);
}

TEST_CASE("A respawned fished NM carries no wait from an earlier landing", "[fishing]")
{
    const auto spawned = timer::time_point{} + 1h;

    auto cooldown = fishingutils::RespawnCooldown{};
    cooldown.arm(10min);
    cooldown.disarm();
    cooldown.start(spawned);
    CHECK(cooldown.isReady(spawned));
}

TEST_CASE("A fished NM that got away waits the time set for it", "[fishing]")
{
    const auto escaped = timer::time_point{} + 1h;

    auto cooldown = fishingutils::RespawnCooldown{};
    cooldown.startAt(escaped + 30min);
    CHECK_FALSE(cooldown.isReady(escaped));
    CHECK(cooldown.isReady(escaped + 30min));
}

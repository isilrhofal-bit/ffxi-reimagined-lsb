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

#include "map/ai/helpers/action_queue.h"
#include "map/entities/npc_entity.h"

#include <catch2/catch_test_macros.hpp>

#include <chrono>

// MapNetworking::parse runs a character's due timers when a client datagram arrives, through
// CAIActionQueue::checkTimers with the time the datagram arrived, so that what they send goes in
// the reply to it (tools/mogsafe/changes/visual_timing_1217). A timer runs once, only after its
// deadline, and a timer queued while that datagram is parsed is not run in its reply.

TEST_CASE("A timer runs once, at the first check after its deadline", "[action_queue]")
{
    CNpcEntity     entity;
    CAIActionQueue queue(&entity);
    int            runs = 0;

    queue.pushAction(queueAction_t(std::chrono::milliseconds(200), false, [&](CBaseEntity*)
                                   {
                                       ++runs;
                                   }));
    const auto deadline = timer::now() + std::chrono::milliseconds(200);

    queue.checkTimers(deadline - std::chrono::milliseconds(50));
    CHECK(runs == 0);

    queue.checkTimers(deadline + std::chrono::milliseconds(50));
    CHECK(runs == 1);

    queue.checkTimers(deadline + std::chrono::milliseconds(100));
    CHECK(runs == 1);
    CHECK(queue.isEmpty());
}

TEST_CASE("A timer queued after a datagram arrived does not run in its reply", "[action_queue]")
{
    CNpcEntity     entity;
    CAIActionQueue queue(&entity);
    int            runs = 0;

    const auto arrival = timer::now();
    queue.pushAction(queueAction_t(std::chrono::milliseconds(0), false, [&](CBaseEntity*)
                                   {
                                       ++runs;
                                   }));

    queue.checkTimers(arrival);
    CHECK(runs == 0);
    CHECK_FALSE(queue.isEmpty());
}

TEST_CASE("checkTimers leaves the actions that wait for the entity's state", "[action_queue]")
{
    CNpcEntity     entity;
    CAIActionQueue queue(&entity);
    int            runs = 0;

    queue.pushAction(queueAction_t(std::chrono::milliseconds(0), true, [&](CBaseEntity*)
                                   {
                                       ++runs;
                                   }));

    queue.checkTimers(timer::now() + std::chrono::seconds(1));
    CHECK(runs == 0);
    CHECK_FALSE(queue.isEmpty());
}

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

// A fished NM's respawn wait, without entities, settings or the database, so that
// src/test/tests/fishing_respawn_tests.cpp can test it on its own. CMobEntity holds one.

#include "common/timer.h"

namespace fishingutils
{

class RespawnCooldown
{
public:
    // Landing a timed NM arms the wait; it starts when the NM dies or despawns
    void arm(timer::duration duration)
    {
        armed_ = duration;
    }

    // A respawned NM carries no wait from an earlier landing
    void disarm()
    {
        armed_ = timer::duration::zero();
    }

    // Starts an armed wait once: a second death or a despawn after the death changes nothing
    void start(timer::time_point now)
    {
        if (armed_ > timer::duration::zero())
        {
            readyAt_ = now + armed_;
            armed_   = timer::duration::zero();
        }
    }

    // A wait set directly, as when the hooked NM got away
    void startAt(timer::time_point readyAt)
    {
        readyAt_ = readyAt;
    }

    [[nodiscard]] auto isReady(timer::time_point now) const -> bool
    {
        return now >= readyAt_;
    }

    [[nodiscard]] auto readyAt() const -> timer::time_point
    {
        return readyAt_;
    }

    [[nodiscard]] auto armed() const -> timer::duration
    {
        return armed_;
    }

private:
    timer::duration   armed_{};
    timer::time_point readyAt_{ timer::time_point::min() };
};

} // namespace fishingutils

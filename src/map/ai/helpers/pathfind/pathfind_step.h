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

#include <cstdint>

struct position_t;

namespace pathfind
{

// Advance `pos` one tick toward `target`, settling `stopShort` yalms short of it.
// Callers pass the path's stop-short only for the final waypoint so corners are rounded, not cut.
// Returns the distance advanced and faces `pos` toward `target`.
auto stepTowards(position_t& pos, const position_t& target, float stepDistance, float stopShort) -> float;

// position_t::moving is the whole u16 that s2c 0x00E writes at 0x18 (entity_update.cpp): Flags0's
// MovTime in the low 13 bits, then RunMode, TargetMode and GroundFlag (bit 15), the last from the
// NPC data's render.moving. The client keeps an entity at the server's height while GroundFlag is
// set. These change only the 13-bit MovTime counter and keep the three flag bits as they are.
constexpr uint16_t kMovTimeMask = 0x1FFF;

constexpr auto advanceMovTime(uint16_t moving, uint16_t step) -> uint16_t
{
    return static_cast<uint16_t>((moving & ~kMovTimeMask) | ((moving + step) & kMovTimeMask));
}

constexpr auto resetMovTime(uint16_t moving) -> uint16_t
{
    return static_cast<uint16_t>(moving & ~kMovTimeMask);
}

} // namespace pathfind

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

// Key items fished up for a quest, without entities or the database, so that
// src/test/tests/fishing_keyitem_tests.cpp can test which one bites on its own.
// Retail evidence: tools/mogsafe/changes/fishing_keyitems_1217. In Beaucedine Glacier [S] every
// cast with Goliath Worm at the three spots of Songbirds in a Snowstorm hooked that spot's key item
// (10 of 10 casts), and none of them was a fish.

#include <cstdint>
#include <span>

namespace fishingutils::keyitem
{

// One fishing_keyitem row: where and on what a key item bites, and its minigame like a fish's
struct Catch
{
    uint16_t zoneId;
    uint8_t  areaId;
    uint16_t keyItem;
    uint16_t baitId;
    uint8_t  sizeType;
    uint8_t  skill;
    uint8_t  difficulty;
    uint8_t  baseDelay;
    uint8_t  baseMove;
};

// "<player> obtained a <key item>!" (zone offset + 0x59, chat type 4): 7162 in Beaucedine Glacier [S]
// https://lens.sruon.dev/c/BL2awP8BSNmR#packet=130080
constexpr uint16_t CatchMessageOffset = 0x59;
constexpr uint8_t  CatchMessageType   = 4;

// The key item that bites: the first row of this zone and area, on this bait, that a quest offers
// and the angler does not hold yet. nullptr when none does, and the cast goes on as usual.
template <typename Held>
[[nodiscard]] auto Select(std::span<const Catch> rows, uint16_t zoneId, uint8_t areaId, uint16_t baitId, std::span<const uint16_t> offered, Held&& held) -> const Catch*
{
    for (const auto& row : rows)
    {
        if (row.zoneId != zoneId || row.areaId != areaId || row.baitId != baitId)
        {
            continue;
        }

        bool isOffered = false;
        for (const auto keyItem : offered)
        {
            if (keyItem == row.keyItem)
            {
                isOffered = true;
            }
        }

        if (isOffered && !held(row.keyItem))
        {
            return &row;
        }
    }

    return nullptr;
}

} // namespace fishingutils::keyitem

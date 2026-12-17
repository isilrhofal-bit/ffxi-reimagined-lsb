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

#include "common/cbasetypes.h"

#include <cstddef>
#include <optional>
#include <span>
#include <vector>

// Which bard songs a new song replaces or drops on its target. CStatusEffectContainer::ApplyBardEffect
// applies the plan; this header holds only the rule, so it is tested without the map server
// (src/test/tests/bard_song_rules_tests.cpp).
//
// Retail, from captures of the recording character (tools/mogsafe/changes/bard_songs_1217):
// - A song replaces only the same song: same status, tier and, for Carol, element. The same song
//   from another caster is replaced too (other_caster).
// - Songs of one status with another tier stay beside each other (Valor Minuet IV beside Minuet V),
//   and so do Carols of one tier with other elements (Wind Carol beside Dark Carol). family_pairs:
//   where such a song left at the landing, it was the caster's song closest to running out, which
//   the limit drops.
// - The limit counts the caster's own songs only. At the limit, the caster's song closest to running
//   out goes, not the one cast first (song_limit_drops: 1448 landings where the two differ, every one
//   dropped the one closest to running out).
// - Singing the same song again at the limit replaces only that song (landings).
// Not settled by any capture, so kept as LSB had them: Etudes of one tier with other stats, and
// Raptor and Chocobo Mazurka (no capture holds such a pair); both still count as the same song.
namespace bardsong
{

// xi::StatusEffect::Carol. Its subPower is the element, plus AUGMENT_SONG_STAT * 100
// (scripts/globals/spells/enhancing_song.lua; scripts/effects/carol.lua unpacks it).
constexpr uint16 CarolStatusId = 216;

struct Song
{
    uint16 statusId = 0;
    uint16 tier     = 0;
    uint16 subPower = 0;
    uint32 casterId = 0; // the effect's SubID: addBardSong passes the caster's id
    int64  endsAt   = 0; // start + duration, in any one unit
};

inline auto isSameSong(const Song& existing, const Song& incoming) -> bool
{
    if (existing.statusId != incoming.statusId || existing.tier != incoming.tier)
    {
        return false;
    }

    if (incoming.statusId == CarolStatusId)
    {
        return existing.subPower % 100 == incoming.subPower % 100;
    }

    return true;
}

struct Plan
{
    bool                       apply = false; // false: the caster may hold no song here (limit 0)
    std::vector<std::size_t>   replaced;      // the same song, from any caster
    std::optional<std::size_t> dropped;       // the caster's song closest to running out, at the limit
};

// onTarget: the target's active songs (not deleted). maxSongs: the caster's limit.
inline auto plan(std::span<const Song> onTarget, const Song& incoming, uint8 maxSongs) -> Plan
{
    Plan result;

    std::size_t                casterSongs = 0;
    std::optional<std::size_t> nearestEnd;
    for (std::size_t i = 0; i < onTarget.size(); ++i)
    {
        const Song& song = onTarget[i];
        if (isSameSong(song, incoming))
        {
            result.replaced.push_back(i);
            continue;
        }

        if (song.casterId != incoming.casterId)
        {
            continue;
        }

        ++casterSongs;
        if (!nearestEnd || song.endsAt < onTarget[*nearestEnd].endsAt)
        {
            nearestEnd = i;
        }
    }

    if (casterSongs < maxSongs)
    {
        result.apply = true;
        return result;
    }

    if (nearestEnd)
    {
        result.apply   = true;
        result.dropped = nearestEnd;
    }

    return result;
}

} // namespace bardsong

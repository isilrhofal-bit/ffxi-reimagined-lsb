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

#include "navmesh_config.h"

#include <algorithm>
#include <cstdint>
#include <optional>
#include <utility>
#include <vector>

//
// NavMeshBakeState
//   Which navmesh a zone should have, and which bake result it may install. Lives on the zone and is
//   used on the main thread only.
//
//   The blocker set (things standing on the floor that the collision data lacks) belongs to the zone,
//   not to one bake: every bake of the zone (start-up, a GM rebuild or reload, a change of the set)
//   includes it. A navmesh with blockers is kept in memory only: the shared navmeshes/<Zone>.nav holds
//   the zone without them, so a server started without the blockers never sees them.
//
//   Every bake gets a generation number. A result is installed only when it is of the newest bake
//   started, so a slow older bake can never replace a newer one. A failed bake leaves the zone on the
//   navmesh it had; setting the same blocker set again then starts a new bake, up to kMaxFailures times.
//
class NavMeshBakeState
{
public:
    // A new blocker set. Returns the generation of the bake to start, or nothing when this set is the
    // one installed or being baked already.
    auto setBlockers(std::vector<NavMeshBlocker> blockers, const float maxSimplificationError) -> std::optional<uint32_t>
    {
        // the edge error only matters while there are blockers
        if (blockers == blockers_ && (blockers.empty() || maxSimplificationError == blockerEdgeError_))
        {
            // installed, being baked, or failed too often to try again
            if (!failed_ || failures_ >= kMaxFailures)
            {
                return std::nullopt;
            }

            return startBake();
        }

        failures_         = 0;
        blockers_         = std::move(blockers);
        blockerEdgeError_ = maxSimplificationError;
        return startBake();
    }

    // A bake of the current blocker set, asked for by something else (start-up, a GM command).
    auto startBake() -> uint32_t
    {
        failed_ = false;
        return ++requested_;
    }

    static constexpr int kMaxFailures = 3; // failed bakes of one set before setting it again stops retrying

    // The blocker set added to a bake's settings. The edge error is the set's when that is lower:
    // a simplified edge may otherwise cut across a thin blocker.
    void apply(NavMeshConfig& config) const
    {
        config.blockers = blockers_;
        if (!blockers_.empty())
        {
            config.maxSimplificationError = std::min(config.maxSimplificationError, blockerEdgeError_);
        }
    }

    // Called on the main thread when a bake has finished. True: install its result.
    // A result of an older bake is dropped. A failure is remembered, so the same set can be baked again.
    auto finish(const uint32_t generation, const bool succeeded) -> bool
    {
        if (generation != requested_)
        {
            return false;
        }

        if (!succeeded)
        {
            failed_ = true;
            ++failures_;
            return false;
        }

        failures_  = 0;
        installed_ = generation;
        return true;
    }

    // Whether a bake of this set may be written to (or read from) the shared navmeshes/<Zone>.nav.
    static auto sharesFile(const NavMeshConfig& config) -> bool
    {
        return config.blockers.empty();
    }

    auto blockers() const -> const std::vector<NavMeshBlocker>&
    {
        return blockers_;
    }

    // The generation of the navmesh the zone has; 0 until one is installed.
    auto installed() const -> uint32_t
    {
        return installed_;
    }

private:
    std::vector<NavMeshBlocker> blockers_{};
    float                       blockerEdgeError_{ NavMeshConfig{}.maxSimplificationError };
    uint32_t                    requested_{};
    uint32_t                    installed_{};
    bool                        failed_{};   // the newest bake failed
    int                         failures_{}; // failed bakes of this set in a row
};

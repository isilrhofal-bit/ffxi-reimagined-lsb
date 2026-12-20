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

#include "map/navmesh/navmesh_bake_state.h"

#include <catch2/catch_test_macros.hpp>

namespace
{

const auto stall = NavMeshBlocker{ .minX = -65.5f, .minZ = -8.0f, .maxX = -63.0f, .maxZ = -5.5f, .floorY = 2.0f };
const auto tree  = NavMeshBlocker{ .minX = 33.0f, .minZ = -32.5f, .maxX = 37.0f, .maxZ = -29.0f, .floorY = 2.069f };

} // namespace

TEST_CASE("NavMeshBakeState puts the blocker set into every bake, a GM rebuild included", "[navmesh]")
{
    auto state = NavMeshBakeState();
    REQUIRE(state.setBlockers({ stall, tree }, 0.5f).has_value());

    // a GM !rebuildnavmesh with its own settings: the blockers are added, the edge error kept low
    auto gm                   = NavMeshConfig{};
    gm.maxSimplificationError = 2.0f;
    state.startBake();
    state.apply(gm);
    CHECK(gm.blockers == std::vector<NavMeshBlocker>{ stall, tree });
    CHECK(gm.maxSimplificationError == 0.5f);

    // a lower edge error asked for by the GM is kept
    auto fine                   = NavMeshConfig{};
    fine.maxSimplificationError = 0.2f;
    state.apply(fine);
    CHECK(fine.maxSimplificationError == 0.2f);
}

TEST_CASE("NavMeshBakeState writes the shared navmesh file only without blockers", "[navmesh]")
{
    auto state = NavMeshBakeState();

    auto plain = NavMeshConfig{};
    state.apply(plain);
    CHECK(NavMeshBakeState::sharesFile(plain));
    CHECK(plain.maxSimplificationError == NavMeshConfig{}.maxSimplificationError);

    REQUIRE(state.setBlockers({ stall }, 0.5f).has_value());
    auto blocked = NavMeshConfig{};
    state.apply(blocked);
    CHECK_FALSE(NavMeshBakeState::sharesFile(blocked));

    // the set taken away (town life off): the next bake is the shared file's again
    REQUIRE(state.setBlockers({}, 0.5f).has_value());
    auto cleared = NavMeshConfig{};
    state.apply(cleared);
    CHECK(NavMeshBakeState::sharesFile(cleared));
}

TEST_CASE("NavMeshBakeState bakes only when the set changed", "[navmesh]")
{
    auto state = NavMeshBakeState();

    // no blockers at start: setting none (town life off) bakes nothing, whatever the edge error
    CHECK_FALSE(state.setBlockers({}, 0.5f).has_value());

    const auto first = state.setBlockers({ stall }, 0.5f);
    REQUIRE(first.has_value());
    CHECK_FALSE(state.setBlockers({ stall }, 0.5f).has_value()); // being baked
    REQUIRE(state.finish(*first, true));
    CHECK(state.installed() == *first);
    CHECK_FALSE(state.setBlockers({ stall }, 0.5f).has_value()); // installed
    CHECK(state.setBlockers({ stall }, 0.4f).has_value());       // another edge error
    CHECK(state.setBlockers({ stall, tree }, 0.4f).has_value()); // a decoration shown
}

TEST_CASE("NavMeshBakeState installs only the newest bake", "[navmesh]")
{
    auto state = NavMeshBakeState();

    const auto withTree    = state.setBlockers({ stall, tree }, 0.5f);
    const auto withoutTree = state.setBlockers({ stall }, 0.5f);
    REQUIRE(withTree.has_value());
    REQUIRE(withoutTree.has_value());

    // the newer bake finishes first; the older one, finishing later, must not replace it
    CHECK(state.finish(*withoutTree, true));
    CHECK_FALSE(state.finish(*withTree, true));
    CHECK(state.installed() == *withoutTree);

    // a GM rebuild started after a set change outdates the set's bake
    const auto setBake = state.setBlockers({ tree }, 0.5f);
    const auto gmBake  = state.startBake();
    CHECK_FALSE(state.finish(*setBake, true));
    CHECK(state.finish(gmBake, true));
    CHECK(state.installed() == gmBake);
}

TEST_CASE("NavMeshBakeState retries a failed bake of the same set, a few times", "[navmesh]")
{
    auto state = NavMeshBakeState();

    auto generation = state.setBlockers({ stall }, 0.5f);
    REQUIRE(generation.has_value());
    CHECK_FALSE(state.finish(*generation, false));
    CHECK(state.installed() == 0); // the zone keeps the navmesh it had

    for (auto attempt = 1; attempt < NavMeshBakeState::kMaxFailures; ++attempt)
    {
        generation = state.setBlockers({ stall }, 0.5f);
        REQUIRE(generation.has_value());
        CHECK_FALSE(state.finish(*generation, false));
    }

    CHECK_FALSE(state.setBlockers({ stall }, 0.5f).has_value()); // given up on this set

    // a new set is tried again
    generation = state.setBlockers({ stall, tree }, 0.5f);
    REQUIRE(generation.has_value());
    CHECK(state.finish(*generation, true));
    CHECK(state.installed() == *generation);
}

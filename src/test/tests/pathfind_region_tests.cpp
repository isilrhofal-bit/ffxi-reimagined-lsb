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

#include "map/ai/helpers/pathfind/path_owner.h"
#include "map/ai/helpers/pathfind/pathfind.h"
#include "map/ai/helpers/pathfind/pathfind_step.h"
#include "map/entities/npc_entity.h"
#include "map/packets/entity_update.h"
#include "map/navmesh/navmesh.h"
#include "map/roam_region.h"

#include "common/utils.h"

#include <catch2/catch_test_macros.hpp>

#include <memory>
#include <string>

namespace
{

// flat ground everywhere: every path is the straight line to its end
class FlatNavMesh final : public NavMesh
{
public:
    auto findPath(const position_t&, const position_t& end, float, AvoidLinks) -> Maybe<PathResult> override
    {
        return PathResult{ { pathpoint_t{ end, 0s, false } }, false };
    }

    auto findRandomPosition(const position_t& start, float) const -> Maybe<position_t> override
    {
        return start;
    }

    auto validPosition(const position_t&) const -> bool override
    {
        return true;
    }

    auto findClosestValidPoint(const position_t& position) const -> Maybe<position_t> override
    {
        return position;
    }

    auto findFurthestValidPoint(const position_t&, const position_t& endPosition) const -> Maybe<position_t> override
    {
        return endPosition;
    }

    auto snapToValidPosition(position_t&) const -> void override
    {
    }

    auto moveAlongSurface(const position_t&, const position_t& end, position_t& result) const -> bool override
    {
        result = end;
        return true;
    }
};

class StubOwner final : public pathfind::PathOwner
{
public:
    StubOwner(position_t position, NavMesh& navMesh)
    : position_(position)
    , navMesh_(navMesh)
    {
    }

    auto position() -> position_t& override
    {
        return position_;
    }

    auto position() const -> const position_t& override
    {
        return position_;
    }

    auto navMesh() -> NavMesh& override
    {
        return navMesh_;
    }

    auto markPositionDirty() -> void override
    {
    }

    auto baseSpeed() const -> uint8 override
    {
        return 40;
    }

    auto updateSpeed(bool) -> uint8 override
    {
        return 40;
    }

    auto isMobEntity() const -> bool override
    {
        return true;
    }

    auto isRoaming() const -> bool override
    {
        return true;
    }

    auto inWater() const -> bool override
    {
        return false;
    }

    auto battleTargetPosition() const -> const position_t* override
    {
        return nullptr;
    }

    auto onPathPoint() -> void override
    {
    }

    auto onPathComplete() -> void override
    {
    }

    auto name() const -> const std::string& override
    {
        return name_;
    }

    auto id() const -> uint32 override
    {
        return 1;
    }

    auto hitboxRadius() const -> float override
    {
        return 0.0f;
    }

private:
    position_t  position_;
    NavMesh&    navMesh_;
    std::string name_{ "stub" };
};

auto squareWithHole() -> RoamRegion
{
    const RoamRegion::Ring outer{ { 0.0f, -10.0f, 0.0f }, { 100.0f, -10.0f, 0.0f }, { 100.0f, -10.0f, 100.0f }, { 0.0f, -10.0f, 100.0f } };
    const RoamRegion::Ring hole{ { 40.0f, -10.0f, 40.0f }, { 60.0f, -10.0f, 40.0f }, { 60.0f, -10.0f, 60.0f }, { 40.0f, -10.0f, 60.0f } };

    return RoamRegion(outer, { hole });
}

// every yalm of the straight leg from `from` to `to` lies in the region
auto legStaysInside(const RoamRegion& region, const position_t& from, const position_t& to) -> bool
{
    const float length = distance(from, to, true);
    for (int step = 0; static_cast<float>(step) * 0.5f <= length; ++step)
    {
        const float along = static_cast<float>(step) * 0.5f;
        const float t     = length > 0.0f ? along / length : 0.0f;
        if (!region.contains(from.x + (to.x - from.x) * t, from.z + (to.z - from.z) * t))
        {
            return false;
        }
    }

    return region.contains(to.x, to.z);
}

} // namespace

TEST_CASE("pathfind: a roam leg never crosses out of its region", "[pathfind][region]")
{
    const auto  region = squareWithHole();
    FlatNavMesh navMesh;

    // hard against the hole, where a drawn step is most likely to want to cross it
    for (const auto& start : { position_t{ 39.0f, -10.0f, 50.0f, 0, 0 }, position_t{ 50.0f, -10.0f, 39.0f, 0, 0 }, position_t{ 2.0f, -10.0f, 2.0f, 0, 0 } })
    {
        for (int i = 0; i < 300; ++i)
        {
            auto      owner    = std::make_unique<StubOwner>(start, navMesh);
            auto*     ownerPtr = owner.get();
            CPathFind pathFind(std::move(owner));

            if (!pathFind.RoamAround(start, 30.0f, 1, 1, xi::RoamFlag::None, &region))
            {
                continue;
            }

            REQUIRE(legStaysInside(region, ownerPtr->position(), pathFind.GetDestination()));
        }
    }
}

TEST_CASE("pathfind: a region mob that cannot sample a leg walks back onto its region", "[pathfind][region]")
{
    const auto  region = squareWithHole();
    FlatNavMesh navMesh;

    // outside the outline every sample fails
    const position_t stranded{ -10.0f, -10.0f, 50.0f, 0, 0 };
    auto             owner    = std::make_unique<StubOwner>(stranded, navMesh);
    auto*            ownerPtr = owner.get();
    CPathFind        pathFind(std::move(owner));

    // the failed sample turns into a walk to a point inside, not cut at the outline
    REQUIRE(pathFind.RoamAround(stranded, 10.0f, 1, 1, xi::RoamFlag::None, &region));
    const auto destination = pathFind.GetDestination();
    CHECK(region.contains(destination.x, destination.z));
    CHECK_FALSE(region.contains(ownerPtr->position().x, ownerPtr->position().z));
}

TEST_CASE("pathfind: movement does not overshoot a sloped waypoint", "[pathfind][region]")
{
    position_t       position{ 0.0f, 0.0f, 0.0f, 0, 0 };
    const position_t target{ 1.0f, 1.0f, 0.0f, 0, 0 };

    SECTION("waypoint within the horizontal step")
    {
        const float moved = pathfind::stepTowards(position, target, 1.25f, 0.0f);
        CHECK(position.x == target.x);
        CHECK(position.y == target.y);
        CHECK(position.z == target.z);
        CHECK(moved == 1.0f);
    }

    SECTION("stopping range still includes height")
    {
        const float moved = pathfind::stepTowards(position, target, 0.1f, 1.25f);
        CHECK(moved == 0.1f);
        CHECK(position.x > 0.0f);
    }
}

namespace
{

// The Mog Dinghy's render.moving in port_san_doria npcs.yaml: GroundFlag (bit 15) and MovTime 1.
constexpr uint16 movTimeDinghyMoving = 0x8001;

// The u16 at 0x18 of the s2c 0x00E an NPC at this position gets: Flags0's MovTime, RunMode,
// TargetMode and GroundFlag (entity_update.cpp, under UPDATE_POS).
auto movingWordSent(const position_t& position) -> uint16
{
    CNpcEntity npc;
    npc.id     = 17727656;
    npc.targid = 0x0A8;
    npc.name   = "Mog_Dinghy";
    npc.status = xi::Status::Normal;
    npc.loc.p  = position;

    CEntityUpdatePacket packet(&npc, ENTITY_UPDATE, UPDATE_POS);
    return static_cast<uint16>(packet.ref<uint8>(0x18) | (packet.ref<uint8>(0x19) << 8));
}

} // namespace

TEST_CASE("pathfind: a walking entity's MovTime keeps the GroundFlag of its data", "[pathfind][movtime]")
{
    FlatNavMesh navMesh;
    position_t  start{ 0.0f, 0.0f, 0.0f, movTimeDinghyMoving, 0 };

    SECTION("a step advances MovTime only")
    {
        auto      owner    = std::make_unique<StubOwner>(start, navMesh);
        auto*     ownerPtr = owner.get();
        CPathFind pathFind(std::move(owner));

        pathFind.StepTo(position_t{ 10.0f, 0.0f, 0.0f, 0, 0 });
        CHECK(ownerPtr->position().moving == 0x8036); // 1 + 0x35, the bit kept
        CHECK(movingWordSent(ownerPtr->position()) == 0x8036);
    }

    SECTION("MovTime wraps inside its 13 bits")
    {
        start.moving       = 0x9FF0; // GroundFlag, MovTime 0x1FF0
        auto      owner    = std::make_unique<StubOwner>(start, navMesh);
        auto*     ownerPtr = owner.get();
        CPathFind pathFind(std::move(owner));

        pathFind.StepTo(position_t{ 10.0f, 0.0f, 0.0f, 0, 0 });
        CHECK(ownerPtr->position().moving == 0x8025); // (0x1FF0 + 0x35) & 0x1FFF
    }

    SECTION("a path step does the same")
    {
        auto      owner    = std::make_unique<StubOwner>(start, navMesh);
        auto*     ownerPtr = owner.get();
        CPathFind pathFind(std::move(owner));

        REQUIRE(pathFind.PathTo(position_t{ 20.0f, 0.0f, 0.0f, 0, 0 }));
        pathFind.FollowPath(timer::now());
        CHECK((ownerPtr->position().moving & 0x8000) == 0x8000);
        CHECK((ownerPtr->position().moving & pathfind::kMovTimeMask) == 0x36);
    }

    SECTION("a warp resets MovTime only")
    {
        auto      owner    = std::make_unique<StubOwner>(start, navMesh);
        auto*     ownerPtr = owner.get();
        CPathFind pathFind(std::move(owner));

        REQUIRE(pathFind.WarpTo(position_t{ 5.0f, 0.0f, 5.0f, 0, 0 }, 1.0f));
        CHECK(ownerPtr->position().moving == 0x8000);
    }

    SECTION("an entity without the flag gets none")
    {
        start.moving       = 0x1FF0;
        auto      owner    = std::make_unique<StubOwner>(start, navMesh);
        auto*     ownerPtr = owner.get();
        CPathFind pathFind(std::move(owner));

        pathFind.StepTo(position_t{ 10.0f, 0.0f, 0.0f, 0, 0 });
        CHECK(ownerPtr->position().moving == 0x0025);
        CHECK((movingWordSent(ownerPtr->position()) & 0x8000) == 0);
    }
}

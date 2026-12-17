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

#include "map/entities/npc_entity.h"
#include "map/packets/entity_update.h"

#include <catch2/catch_test_macros.hpp>

#include <set>
#include <string>
#include <vector>

// A door that npcs.yaml gives no status is retail's status byte 2, HideFlag
// (tools/mogsafe/changes/door_status_1217). These tests load such a door as zoneutils::InsertNPCs
// does (CNpcEntity::setLoadedStatus), hide and show it at runtime as hideNPC and showNPC do
// (src/map/lua/lua_base_entity.cpp: the status, then the packet they send), and spawn it for one
// character as CZoneEntities::SpawnNPCs does: its visibility is CNpcEntity::spawnable(), and
// syncSpawnListWithGrid despawns a listed entity that is no longer visible and spawns an unlisted
// one that is. Each packet is the map server's own CEntityUpdatePacket.

namespace
{

constexpr uint32 doorId     = 17629729; // Quicksand Caves _5sm
constexpr uint16 doorTargId = 0x21;

struct Sent
{
    std::string kind;
    uint8       sendFlags;  // 0x0A
    uint8       statusByte; // 0x20
};

auto send(CNpcEntity& npc, ENTITYUPDATE type, uint8 updatemask) -> Sent
{
    CEntityUpdatePacket packet(&npc, type, updatemask);
    const auto          kind = [&]() -> std::string
    {
        if (type == ENTITY_SPAWN)
        {
            return "spawn";
        }

        if (type == ENTITY_DESPAWN)
        {
            return "despawn";
        }

        return "update";
    }();

    return { kind, packet.ref<uint8>(0x0A), packet.ref<uint8>(0x20) };
}

// One pass of the character's NPC spawn list over this NPC, as syncSpawnListWithGrid makes it.
void sync(std::set<uint32>& spawnList, CNpcEntity& npc, std::vector<Sent>& sent)
{
    const bool listed = spawnList.contains(npc.id);
    if (listed && !npc.spawnable())
    {
        spawnList.erase(npc.id);
        sent.push_back(send(npc, ENTITY_DESPAWN, UPDATE_NONE));
    }
    else if (!listed && npc.spawnable())
    {
        spawnList.insert(npc.id);
        sent.push_back(send(npc, ENTITY_SPAWN, UPDATE_ALL_MOB));
    }
}

void makeDoor(CNpcEntity& npc, xi::Status loaded)
{
    npc.id        = doorId;
    npc.targid    = doorTargId;
    npc.look.size = MODEL_DOOR;
    npc.animation = xi::Animation::CloseDoor;
    npc.setLoadedStatus(loaded);
}

} // namespace

TEST_CASE("A door without status is spawned with HideFlag, despawned when hidden and spawned again when shown", "[npc][door]")
{
    CNpcEntity door;
    makeDoor(door, xi::Status::Disappear);
    CHECK(door.status == xi::Status::Normal);
    CHECK(door.hideFlag());

    std::set<uint32>  spawnList;
    std::vector<Sent> sent;

    sync(spawnList, door, sent); // the character comes in range

    door.animation = xi::Animation::OpenDoor; // the door opens: PostTick sends the update
    sent.push_back(send(door, ENTITY_UPDATE, UPDATE_HP));

    door.status = xi::Status::Disappear; // hideNPC
    sent.push_back(send(door, ENTITY_DESPAWN, UPDATE_NONE));
    sync(spawnList, door, sent);
    sync(spawnList, door, sent); // later passes send nothing while it is hidden

    door.status = xi::Status::Normal; // the hide time ends
    sent.push_back(send(door, ENTITY_UPDATE, UPDATE_COMBAT));
    sync(spawnList, door, sent);

    std::vector<std::string> kinds;
    for (const auto& packet : sent)
    {
        kinds.push_back(packet.kind);
    }

    // The despawn that hideNPC sends, and the spawn list's own despawn when it drops the door.
    CHECK(kinds == std::vector<std::string>{ "spawn", "update", "despawn", "despawn", "update", "spawn" });
    CHECK(spawnList.contains(doorId));
    REQUIRE(sent.size() == 6);

    // While in the world, every packet carries HideFlag and only it: retail's status byte 2.
    CHECK(sent[0].statusByte == 0x02);
    CHECK(sent[1].statusByte == 0x02);
    CHECK(sent[5].statusByte == 0x02);
    CHECK(sent[2].sendFlags == 0x30);
    CHECK(sent[5].sendFlags == UPDATE_ALL_MOB);
}

TEST_CASE("A door with status normal is sent without HideFlag", "[npc][door]")
{
    CNpcEntity door;
    makeDoor(door, xi::Status::Normal);
    CHECK_FALSE(door.hideFlag());
    CHECK(door.spawnable());
    CHECK(send(door, ENTITY_SPAWN, UPDATE_ALL_MOB).statusByte == 0x00);
}

TEST_CASE("An NPC other than a door without status stays out of the world", "[npc][door]")
{
    CNpcEntity npc;
    npc.id        = doorId + 1;
    npc.look.size = MODEL_STANDARD;
    npc.setLoadedStatus(xi::Status::Disappear);
    CHECK_FALSE(npc.hideFlag());
    CHECK(npc.status == xi::Status::Disappear);
    CHECK_FALSE(npc.spawnable());
}

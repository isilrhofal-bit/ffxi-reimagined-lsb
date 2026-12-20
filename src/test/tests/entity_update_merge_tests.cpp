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

#include <cstring>
#include <string>
#include <vector>

// CCharEntity::updateEntityPacket keeps one pending s2c 0x00E per entity and merges every later
// update for that entity into it with CEntityUpdatePacket::updateWith. A dynamic entity that
// luautils::GenerateDynamicEntity makes (town life's people, among others) is renamed and queues
// UPDATE_ALL_CHAR, so a character that spawns it in the same tick gets its spawn and that update
// merged into one packet. These tests build that packet as the map server does: the constructor
// for the spawn, then updateWith for the update.

namespace
{

constexpr uint32 mergeNpcId     = 17719999;
constexpr uint16 mergeNpcTargId = 0x712; // dynamic entities start at 0x700
constexpr uint16 mergeGear[8]   = { 0x1010, 0x2020, 0x3030, 0x4040, 0x5050, 0x6060, 0x7070, 0x8080 };

void makeEquippedNpc(CNpcEntity& npc, bool renamed, uint16 targid = mergeNpcTargId)
{
    npc.id         = mergeNpcId;
    npc.targid     = targid;
    npc.name       = "DE_Rosane";
    npc.packetName = "Rosane";
    npc.isRenamed  = renamed;
    npc.status     = xi::Status::Normal;

    npc.look.size    = MODEL_EQUIPPED;
    npc.look.face    = 3;
    npc.look.race    = 2;
    npc.look.head    = mergeGear[0];
    npc.look.body    = mergeGear[1];
    npc.look.hands   = mergeGear[2];
    npc.look.legs    = mergeGear[3];
    npc.look.feet    = mergeGear[4];
    npc.look.main    = mergeGear[5];
    npc.look.sub     = mergeGear[6];
    npc.look.ranged  = mergeGear[7];
    npc.loc.p.x      = 10.5f;
    npc.loc.p.y      = -2.0f;
    npc.loc.p.z      = 30.25f;
    npc.loc.p.moving = 0;
}

auto bytes(const CEntityUpdatePacket& packet) -> std::vector<uint8>
{
    std::vector<uint8> out(PACKET_SIZE);
    std::memcpy(out.data(), &packet.ref<uint8>(0), PACKET_SIZE);
    return out;
}

auto lookAt0x30(const CEntityUpdatePacket& packet) -> look_t
{
    look_t look;
    std::memcpy(&look, &packet.ref<uint8>(0x30), sizeof(look_t));
    return look;
}

auto nameAt(const CEntityUpdatePacket& packet, std::size_t offset) -> std::string
{
    return std::string(reinterpret_cast<const char*>(&packet.ref<uint8>(offset)));
}

void checkGear(const CEntityUpdatePacket& packet, const CNpcEntity& npc)
{
    const auto look = lookAt0x30(packet);
    CHECK(look.size == MODEL_EQUIPPED);
    CHECK(look.modelid == npc.look.modelid);
    CHECK(look.head == mergeGear[0]);
    CHECK(look.body == mergeGear[1]);
    CHECK(look.hands == mergeGear[2]);
    CHECK(look.legs == mergeGear[3]);
    CHECK(look.feet == mergeGear[4]);
    CHECK(look.main == mergeGear[5]);
    CHECK(look.sub == mergeGear[6]);
    CHECK(look.ranged == mergeGear[7]);
}

} // namespace

TEST_CASE("A renamed dynamic NPC's spawn keeps its gear and long name when an update is merged into it", "[npc][entity_update]")
{
    CNpcEntity npc;
    makeEquippedNpc(npc, true);

    CEntityUpdatePacket fresh(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);

    // SpawnNPCs queues the spawn, then PostTick merges GenerateDynamicEntity's UPDATE_ALL_CHAR.
    CEntityUpdatePacket merged(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    merged.updateWith(&npc, ENTITY_UPDATE, UPDATE_ALL_CHAR);

    CHECK(merged.ref<uint8>(0x0A) == 0x57); // the long-name spawn layout
    CHECK(merged.ref<uint8>(0x18) == 0x01); // its marker: the name is at 0x44
    CHECK(merged.getSize() == 0x58);        // setSize(0x56), rounded up to 4
    checkGear(merged, npc);
    CHECK(nameAt(merged, 0x44) == "Rosane");

    // Nothing of the update's layout is left: the merged packet is the spawn the entity has now.
    CHECK(bytes(merged) == bytes(fresh));
}

TEST_CASE("A renamed dynamic NPC that moved before its merged update spawns where it is now", "[npc][entity_update]")
{
    CNpcEntity npc;
    makeEquippedNpc(npc, true);

    CEntityUpdatePacket merged(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    npc.loc.p.x = 12.0f;
    merged.updateWith(&npc, ENTITY_UPDATE, UPDATE_POS);
    merged.updateWith(&npc, ENTITY_UPDATE, UPDATE_ALL_CHAR);

    CHECK(merged.ref<float>(0x0C) == 12.0f);
    CHECK(merged.ref<uint8>(0x0A) == 0x57);
    checkGear(merged, npc);
    CHECK(nameAt(merged, 0x44) == "Rosane");
    CHECK(bytes(merged) == bytes(CEntityUpdatePacket(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB)));
}

TEST_CASE("A spawn merged into a pending update of a renamed dynamic NPC is the plain spawn", "[npc][entity_update]")
{
    CNpcEntity npc;
    makeEquippedNpc(npc, true);

    CEntityUpdatePacket merged(&npc, ENTITY_UPDATE, UPDATE_POS);
    merged.updateWith(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);

    CHECK(bytes(merged) == bytes(CEntityUpdatePacket(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB)));
}

TEST_CASE("A despawn merged into a pending spawn stays a despawn, and a later update does not respawn it", "[npc][entity_update]")
{
    CNpcEntity npc;
    makeEquippedNpc(npc, true);

    CEntityUpdatePacket merged(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    merged.updateWith(&npc, ENTITY_DESPAWN, UPDATE_NONE);
    CHECK((merged.ref<uint8>(0x0A) & 0x20) == 0x20); // SendFlg.Despawn

    merged.updateWith(&npc, ENTITY_UPDATE, UPDATE_POS);
    CHECK((merged.ref<uint8>(0x0A) & 0x20) == 0x20);
    CHECK(merged.ref<uint8>(0x18) == 0x00); // not rebuilt as the long-name spawn
}

TEST_CASE("A non-renamed equipped NPC's spawn and merged update send the gear without the name bit", "[npc][entity_update]")
{
    CNpcEntity npc;
    makeEquippedNpc(npc, false);

    CEntityUpdatePacket spawn(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    CHECK(spawn.ref<uint8>(0x0A) == 0x57);
    CHECK(spawn.getSize() == 0x48);
    CHECK(spawn.ref<uint8>(0x18) == 0x00);
    checkGear(spawn, npc);
    CHECK(spawn.ref<uint8>(0x44) == 0);

    // The update's name bit would point the client at 0x34, where the gear is.
    CEntityUpdatePacket merged(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    merged.updateWith(&npc, ENTITY_UPDATE, UPDATE_ALL_CHAR);
    CHECK(bytes(merged) == bytes(spawn));

    // An update queued before the spawn is covered by the spawn.
    CEntityUpdatePacket earlier(&npc, ENTITY_UPDATE, UPDATE_ALL_CHAR);
    earlier.updateWith(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    CHECK(bytes(earlier) == bytes(spawn));
}

TEST_CASE("A renamed equipped NPC at a static index spawns with its gear and its name at 0x44", "[npc][entity_update]")
{
    CNpcEntity npc;
    makeEquippedNpc(npc, true, 0x50);

    CEntityUpdatePacket spawn(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
    CHECK(spawn.ref<uint8>(0x0A) == 0x57);
    CHECK(spawn.ref<uint8>(0x18) == 0x01);
    CHECK(spawn.getSize() == 0x58);
    checkGear(spawn, npc);
    CHECK(nameAt(spawn, 0x44) == "Rosane");
}

TEST_CASE("A renamed equipped NPC's look update sends the gear: no name at a dynamic index, the long name at a static one", "[npc][entity_update]")
{
    CNpcEntity dynamicNpc;
    makeEquippedNpc(dynamicNpc, true);
    CEntityUpdatePacket dynamicLook(&dynamicNpc, ENTITY_UPDATE, UPDATE_ALL_CHAR);
    CHECK(dynamicLook.ref<uint8>(0x0A) == 0x17); // as retail's Fellow updates: the client keeps the name
    checkGear(dynamicLook, dynamicNpc);

    CNpcEntity staticNpc;
    makeEquippedNpc(staticNpc, true, 0x50);
    CEntityUpdatePacket staticLook(&staticNpc, ENTITY_UPDATE, UPDATE_ALL_CHAR);
    CHECK(staticLook.ref<uint8>(0x0A) == 0x57); // Name2 instead of the name bit: the name is at 0x44
    CHECK(staticLook.ref<uint8>(0x18) == 0x01);
    checkGear(staticLook, staticNpc);
    CHECK(nameAt(staticLook, 0x44) == "Rosane");
}

TEST_CASE("A renamed equipped NPC's update without its look still sends its name", "[npc][entity_update]")
{
    for (const uint16 targid : { uint16{ 0x50 }, mergeNpcTargId })
    {
        CNpcEntity npc;
        makeEquippedNpc(npc, true, targid);
        CEntityUpdatePacket moved(&npc, ENTITY_UPDATE, UPDATE_POS);
        CHECK(moved.ref<uint8>(0x0A) == 0x09);
        if (targid < 0x400)
        {
            CHECK(moved.ref<uint8>(0x34) == 0x01);
            CHECK(nameAt(moved, 0x35) == "Rosane");
        }
        else
        {
            CHECK(nameAt(moved, 0x34) == "Rosane");
        }
    }
}

TEST_CASE("No packet sends an equipped look with the name bit, and every packet with the look bit carries the gear", "[npc][entity_update]")
{
    // Every entity kind, every packet type and update mask, alone and merged into a spawn.
    for (const bool renamed : { false, true })
    {
        for (const uint16 lookSize : { uint16{ MODEL_EQUIPPED }, uint16{ MODEL_CHOCOBO } })
        {
            for (const uint16 targid : { uint16{ 0x50 }, mergeNpcTargId })
            {
                for (uint8 mask = 0; mask <= UPDATE_ALL_CHAR; ++mask)
                {
                    CNpcEntity npc;
                    makeEquippedNpc(npc, renamed, targid);
                    npc.look.size = lookSize;

                    CEntityUpdatePacket alone(&npc, ENTITY_UPDATE, mask);
                    CEntityUpdatePacket merged(&npc, ENTITY_SPAWN, UPDATE_ALL_MOB);
                    merged.updateWith(&npc, ENTITY_UPDATE, mask);
                    CEntityUpdatePacket despawn(&npc, ENTITY_DESPAWN, UPDATE_NONE);

                    for (auto* packet : { &alone, &merged, &despawn })
                    {
                        const uint8 sendFlg = packet->ref<uint8>(0x0A);
                        INFO("renamed " << renamed << " look " << lookSize << " targid " << targid << " mask " << int{ mask } << " SendFlg " << int{ sendFlg });
                        if ((sendFlg & UPDATE_LOOK) != 0)
                        {
                            CHECK((sendFlg & UPDATE_NAME) == 0);
                            const auto look = lookAt0x30(*packet);
                            CHECK(look.size == lookSize);
                            CHECK(look.head == mergeGear[0]);
                            CHECK(look.ranged == mergeGear[7]);
                        }
                    }
                }
            }
        }
    }
}

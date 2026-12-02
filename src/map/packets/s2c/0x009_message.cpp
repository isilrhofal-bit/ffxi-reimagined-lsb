/*
===========================================================================

  Copyright (c) 2025 LandSandBoat Dev Teams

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

#include "0x009_message.h"

#include "common/utils.h"
#include "entities/char_entity.h"
#include "enums/msg_std.h"

#include <cstring>

namespace
{

// The client reads each ParaN with atoi into an int32_t (XiPackets world/server/0x0009), so a
// parameter is written as the signed decimal of its 32 bits. "-100" reaches the client as -100
// whatever its atoi does on overflow; the unsigned form "4294967196" relies on atoi wrapping.
auto para(const uint32 value) -> int32
{
    return static_cast<int32>(value);
}

} // namespace

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const MsgStd messageID)
{
    this->setSize(0x10);
    auto& packet = this->data();

    packet.MesNo = static_cast<uint16>(messageID);
}

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const uint16 messageID)
{
    this->setSize(0x10);
    auto& packet = this->data();

    packet.MesNo = messageID;
}

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const uint32 param0, const MsgStd messageID)
{
    auto& packet = this->data();

    packet.MesNo = static_cast<uint16>(messageID);

    snprintf(packet.Data, sizeof(packet.Data), "Para0 %d ", para(param0));
    this->setSizeFromData();
}

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const std::string& string2, const MsgStd messageID)
{
    auto& packet = this->data();

    packet.MesNo = static_cast<uint16>(messageID);

    snprintf(packet.Data, 24, "string2 %s", string2.c_str());
    this->setSizeFromData();
}

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const uint32 param0, const uint32 param1, const uint16 messageID)
{
    auto& packet = this->data();

    packet.MesNo = messageID;
    snprintf(packet.Data, sizeof(packet.Data), "Para0 %d Para1 %d", para(param0), para(param1));
    this->setSizeFromData();
}

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(CCharEntity* PChar, const uint32 param0, const uint32 param1, const MsgStd messageID)
{
    this->setSize(0x24);
    auto& packet = this->data();

    packet.MesNo = static_cast<uint16>(messageID);
    if (PChar != nullptr)
    {
        packet.UniqueNo = PChar->id;
        packet.ActIndex = PChar->targid;

        if (messageID == MsgStd::Examine)
        {
            packet.Attr = 0x10;

            snprintf(packet.Data, 24, "string2 %s", PChar->getName().c_str());
            this->setSizeFromData();
        }
        else if (messageID == MsgStd::MonstrosityCheckIn || messageID == MsgStd::MonstrosityCheckOut)
        {
            snprintf(packet.Data, 24, "string2 %s", PChar->getName().c_str());
            this->setSizeFromData();
        }
    }
    else
    {
        snprintf(packet.Data, sizeof(packet.Data), "Para0 %d Para1 %d", para(param0), para(param1));
        this->setSizeFromData();
    }
}

GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const uint32 param0, const uint32 param1, const uint32 param2, const uint32 param3, const MsgStd messageID)
{
    auto& packet = this->data();
    packet.MesNo = static_cast<uint16>(messageID);

    snprintf(packet.Data, sizeof(packet.Data), "Para0 %d Para1 %d Para2 %d Para3 %d", para(param0), para(param1), para(param2), para(param3));
    this->setSizeFromData();
}

// Only used with MsgStd::DiceRoll (/random)
GP_SERV_COMMAND_MESSAGE::GP_SERV_COMMAND_MESSAGE(const CCharEntity* PChar, const uint32 param0, const MsgStd messageID)
{
    auto& packet = this->data();
    packet.MesNo = static_cast<uint16>(messageID);

    snprintf(packet.Data, sizeof(packet.Data), "string2 %s string3 %u", PChar->getName().c_str(), param0);
    this->setSizeFromData();
}

// The header (4 bytes) and the fixed fields (9) come before Data; 0x10 + its length leaves room
// for the NUL, so the client finds the end of the text inside the packet.
void GP_SERV_COMMAND_MESSAGE::setSizeFromData()
{
    this->setSize(roundUpToNearestFour(static_cast<uint32>(0x10 + std::strlen(this->data().Data))));
}

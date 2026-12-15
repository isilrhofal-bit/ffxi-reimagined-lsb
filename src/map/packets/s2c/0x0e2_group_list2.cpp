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

#include "0x0e2_group_list2.h"

#include "common/utils.h"

#include <algorithm>
#include <cstring>

auto groupAttrOf(const uint16_t memberFlags) -> GP_GROUP_ATTR
{
    GP_GROUP_ATTR attr{};
    attr.PartyNo           = (memberFlags >> 0) & 0x03;
    attr.PartyLeaderFlg    = (memberFlags >> 2) & 0x01;
    attr.AllianceLeaderFlg = (memberFlags >> 3) & 0x01;
    attr.PartyRFlg         = (memberFlags >> 4) & 0x01;
    attr.AllianceRFlg      = (memberFlags >> 5) & 0x01;
    attr.unknown06         = (memberFlags >> 6) & 0x01;
    attr.unknown07         = (memberFlags >> 7) & 0x01;
    return attr;
}

GP_SERV_COMMAND_GROUP_LIST2::GP_SERV_COMMAND_GROUP_LIST2(const GroupList2Member& member)
{
    auto& packet = this->data();

    packet.UniqueNo = member.UniqueNo;
    packet.Hp       = member.Hp;
    packet.Mp       = member.Mp;
    packet.Tp       = member.Tp;
    packet.GAttr    = member.GAttr;
    packet.ActIndex = member.ActIndex;
    packet.Hpp      = member.Hpp;
    packet.Mpp      = member.Mpp;
    packet.ZoneNo   = member.ZoneNo;
    packet.mjob_no  = member.mjob_no;
    packet.mjob_lv  = member.mjob_lv;
    packet.sjob_no  = member.sjob_no;
    packet.sjob_lv  = member.sjob_lv;

    const auto nameSize       = std::min<size_t>(member.Name.size(), sizeof(packet.Name));
    const auto packetNameSize = roundUpToNearestFour(static_cast<uint32_t>(nameSize)) + 4; // Always 4 bytes of padding after name
    std::memcpy(packet.Name, member.Name.c_str(), nameSize);

    this->setSize(sizeof(GP_SERV_HEADER) + sizeof(PacketData) - sizeof(packet.Name) + packetNameSize);
}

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

#include "map/enums/msg_std.h"
#include "map/moghouse_container.h"
#include "map/packets/s2c/0x009_message.h"
#include "map/packets/s2c/0x00a_login.h"
#include "map/packets/s2c/0x0de_group_solicit_no.h"
#include "map/packets/s2c/0x0e2_group_list2.h"

#include <catch2/catch_test_macros.hpp>

#include <array>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

// The expected bytes are retail packets from retail-ref/pktlog-2026-12-10/pktlog_20261210_201213.log.
// Each comparison starts after the 4-byte header, whose sync counter differs per packet.

namespace
{

constexpr std::size_t headerSize = 4;

auto bytesOf(const std::string& hex) -> std::vector<uint8_t>
{
    std::vector<uint8_t> out;
    for (std::size_t i = 0; i + 1 < hex.size(); i += 2)
    {
        out.push_back(static_cast<uint8_t>(std::stoul(hex.substr(i, 2), nullptr, 16)));
    }

    return out;
}

template <typename T>
void checkBody(T& packet, const std::string& retailHex)
{
    const auto retail = bytesOf(retailHex);
    REQUIRE(packet.getSize() == retail.size());
    for (std::size_t i = headerSize; i < retail.size(); ++i)
    {
        INFO("byte " << i);
        CHECK(packet.template ref<uint8_t>(i) == retail[i]);
    }
}

} // namespace

TEST_CASE("Layout end sends the moghancement as message 179 with Para0", "[moghouse]")
{
    constexpr uint32_t      moghancementKeyItem = 542;
    GP_SERV_COMMAND_MESSAGE packet(moghancementKeyItem, MsgStd::KeyItemObtained);
    checkBody(packet, "090e7600000000000000b30000506172613020353432200000000000");
}

TEST_CASE("Open and Close Mog House send 0x0DE with Reason 4", "[moghouse]")
{
    GP_SERV_COMMAND_GROUP_SOLICIT_NO packet(GroupSolicitNoReason::Normal);
    // Retail's close answer has 0x09 in the first padding byte; XiPackets lists the byte as unused.
    checkBody(packet, "de04880004000000");
}

TEST_CASE("Open and Close Mog House send the owner's own 0x0E2 entry", "[moghouse]")
{
    GroupList2Member member{
        .UniqueNo = 0x0002D1BB,
        .Hp       = 2530,
        .Mp       = 285,
        .Tp       = 0,
        .ActIndex = 0x0473,
        .Hpp      = 100,
        .Mpp      = 100,
        .ZoneNo   = 230,
        .Name     = "Bridge",
    };
    member.GAttr.unknown06 = 1;

    GP_SERV_COMMAND_GROUP_LIST2 packet(member);
    // The retail name bytes are replaced with a test name of the same length.
    checkBody(packet, "e21a8800bbd10200e20900001d01000000000000400000007304000000646400e600000000000000"
                      "427269646765000000000000");
}

TEST_CASE("The own 0x0E2 entry keeps the party state", "[moghouse]")
{
    // party.h PARTYFLAG: PARTY_SECOND 0x01, PARTY_THIRD 0x02, PARTY_LEADER 0x04, ALLIANCE_LEADER 0x08,
    // PARTY_QM 0x10, PARTY_MOGHOUSE 0x200. Each case sets other bits than its neighbours.
    const GP_GROUP_ATTR thirdLeader = groupAttrOf(0x02 | 0x04 | 0x200);
    CHECK(thirdLeader.PartyNo == 2);
    CHECK(thirdLeader.PartyLeaderFlg == 1);
    CHECK(thirdLeader.AllianceLeaderFlg == 0);
    CHECK(thirdLeader.PartyRFlg == 0);
    CHECK(thirdLeader.unknown06 == 0);
    CHECK(thirdLeader.unused == 0);

    const GP_GROUP_ATTR secondAllianceQm = groupAttrOf(0x01 | 0x08 | 0x10);
    CHECK(secondAllianceQm.PartyNo == 1);
    CHECK(secondAllianceQm.PartyLeaderFlg == 0);
    CHECK(secondAllianceQm.AllianceLeaderFlg == 1);
    CHECK(secondAllianceQm.PartyRFlg == 1);

    const GP_GROUP_ATTR solo = groupAttrOf(0);
    CHECK(solo.PartyNo == 0);
    CHECK(solo.PartyLeaderFlg == 0);
}

TEST_CASE("The 0x00A sub-map byte is 0x38 on 1F and 0x3A on 2F", "[moghouse]")
{
    CHECK(MyroomSubMapBase == 0x38);
    CHECK((MyroomSubMapBase | MyroomSubMapSecondFloor) == 0x3A);
}

TEST_CASE("The owner's process sets PARTY_MOGHOUSE on its party row as the house is", "[moghouse]")
{
    // A row the leader's process inserted for a member who joined from another process: flags without the bit.
    constexpr uint16 inserted = PARTY_SECOND | PARTY_LEADER;
    CHECK(mogHousePartyFlags(inserted, true) == (inserted | PARTY_MOGHOUSE));
    CHECK(mogHousePartyFlags(inserted, false) == inserted);

    // A row that has it: kept while open (no second write), cleared when the house is closed.
    constexpr uint16 open = PARTY_THIRD | PARTY_QM | PARTY_SYNC | PARTY_MOGHOUSE;
    CHECK(mogHousePartyFlags(open, true) == open);
    CHECK(mogHousePartyFlags(open, false) == (PARTY_THIRD | PARTY_QM | PARTY_SYNC));

    CHECK(mogHousePartyFlags(0, true) == PARTY_MOGHOUSE);
}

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

#include "map/aman.h"
#include "map/enums/msg_std.h"
#include "map/packets/s2c/0x009_message.h"

#include <catch2/catch_test_macros.hpp>

#include <cstddef>
#include <memory>
#include <string>

namespace
{

using Unit = AssistChannelExpiringTime::Unit;

constexpr std::size_t mesNoOffset = 0x0A;
constexpr std::size_t dataOffset  = 0x0D;
constexpr uint32      maxValue    = 4294967295U;

// The Data text the client receives: the bytes inside the packet's declared size, up to the first NUL.
auto receivedData(GP_SERV_COMMAND_MESSAGE& packet) -> std::string
{
    auto text = std::string{};
    for (std::size_t i = dataOffset; i < packet.getSize(); ++i)
    {
        const auto byte = packet.ref<char>(i);
        if (byte == '\0')
        {
            return text;
        }

        text += byte;
    }

    FAIL("Data is not NUL-terminated inside the packet size " << packet.getSize() << ": \"" << text << "\"");
    return text;
}

auto mesNo(GP_SERV_COMMAND_MESSAGE& packet) -> uint16
{
    return packet.ref<uint16>(mesNoOffset);
}

} // namespace

TEST_CASE("AssistChannelExpiring shows hours with Para1 1 from one hour up", "[aman]")
{
    const auto check = [](const uint32 seconds, const uint32 value)
    {
        const auto time = assistChannelExpiringTime(seconds);
        CHECK(time.value == value);
        CHECK(time.unit == Unit::Hour);
    };

    check(23 * 3600 + 59 * 60 + 59, 23);
    check(3 * 3600, 3);
    check(2 * 3600 + 59 * 60, 2); // Rounded down, as LSB did before; retail's rounding is not captured.
    check(3600, 1);
}

TEST_CASE("AssistChannelExpiring shows minutes with Para1 0 under one hour, at least 1", "[aman]")
{
    const auto check = [](const uint32 seconds, const uint32 value)
    {
        const auto time = assistChannelExpiringTime(seconds);
        CHECK(time.value == value);
        CHECK(time.unit == Unit::Minute);
    };

    check(3599, 59);
    check(59 * 60, 59);
    check(60, 1);
    check(59, 1);
    check(30, 1);
    check(1, 1);
}

TEST_CASE("The Assist Channel expiry message onZoneIn sends", "[aman]")
{
    auto threeHours = assistChannelExpiryMessage(3 * 3600);
    CHECK(mesNo(*threeHours) == 317);
    CHECK(receivedData(*threeHours) == "Para0 3 Para1 1 Para2 0 Para3 0");

    auto thirtySeconds = assistChannelExpiryMessage(30);
    CHECK(mesNo(*thirtySeconds) == 317);
    CHECK(receivedData(*thirtySeconds) == "Para0 1 Para1 0 Para2 0 Para3 0");

    auto expired = assistChannelExpiryMessage(0);
    CHECK(mesNo(*expired) == 318);
    CHECK(receivedData(*expired).empty());
}

TEST_CASE("Assist Channel playtime left is clamped at 0 once the expiry has passed", "[aman]")
{
    CHECK(assistChannelRemainingPlaytime(1000, 400) == 600);
    CHECK(assistChannelRemainingPlaytime(1000, 999) == 1);
    CHECK(assistChannelRemainingPlaytime(1000, 1000) == 0);
    CHECK(assistChannelRemainingPlaytime(1000, 1001) == 0);          // Wrapped to 4294967295 before.
    CHECK(assistChannelRemainingPlaytime(1000, 864000 + 1000) == 0); // Far past expiry.
}

TEST_CASE("GP_SERV_COMMAND_MESSAGE keeps every parameter and the NUL inside the packet", "[aman][packets]")
{
    SECTION("one parameter")
    {
        auto packet = GP_SERV_COMMAND_MESSAGE(17000000U, MsgStd::CannotTradeWithTarget);
        CHECK(receivedData(packet) == "Para0 17000000 ");

        auto widest = GP_SERV_COMMAND_MESSAGE(2147483647U, MsgStd::CannotTradeWithTarget);
        CHECK(receivedData(widest) == "Para0 2147483647 ");

        auto negative = GP_SERV_COMMAND_MESSAGE(maxValue, MsgStd::CannotTradeWithTarget);
        CHECK(receivedData(negative) == "Para0 -1 ");
    }

    SECTION("two parameters with a uint16 message id")
    {
        auto packet = GP_SERV_COMMAND_MESSAGE(2147483647U, 2147483648U, static_cast<uint16>(MsgStd::ThrowAway));
        CHECK(receivedData(packet) == "Para0 2147483647 Para1 -2147483648");
    }

    SECTION("two parameters without a character")
    {
        auto packet = GP_SERV_COMMAND_MESSAGE(nullptr, 2147483647U, 2147483648U, MsgStd::ThrowAway);
        CHECK(receivedData(packet) == "Para0 2147483647 Para1 -2147483648");
    }

    SECTION("four parameters")
    {
        auto packet = GP_SERV_COMMAND_MESSAGE(59, 0, 0, 0, MsgStd::AssistChannelExpiring);
        CHECK(mesNo(packet) == 317);
        CHECK(receivedData(packet) == "Para0 59 Para1 0 Para2 0 Para3 0");

        auto widest = GP_SERV_COMMAND_MESSAGE(2147483648U, 2147483648U, 2147483648U, 2147483648U, MsgStd::Compass);
        CHECK(receivedData(widest) == "Para0 -2147483648 Para1 -2147483648 Para2 -2147483648 Para3 -2147483648");
        CHECK(widest.getSize() % 4 == 0);
    }

    SECTION("strings")
    {
        auto packet = GP_SERV_COMMAND_MESSAGE(std::string("Abcdefghijklmno"), MsgStd::NotProposedAnything);
        CHECK(receivedData(packet) == "string2 Abcdefghijklmno");

        // The CCharEntity constructors (Examine, Monstrosity, DiceRoll) are not built here: a CCharEntity
        // reads settings when created and writes its death time to the database when destroyed.
    }
}

// The compass template (system message 239) prints X, Y, Z and the direction from Para0 to Para3.
// The client reads them with atoi into int32, so negative coordinates are written signed.
TEST_CASE("Compass coordinates arrive as signed decimals", "[packets]")
{
    const int32 x = -100;
    const int32 y = 25;
    const int32 z = -3;

    auto packet = GP_SERV_COMMAND_MESSAGE(x, y, z, 128, MsgStd::Compass);
    CHECK(mesNo(packet) == 239);
    CHECK(receivedData(packet) == "Para0 -100 Para1 25 Para2 -3 Para3 128");
}

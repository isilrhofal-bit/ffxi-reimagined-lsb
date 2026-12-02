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
#include <string>

namespace
{

using Unit = AssistChannelExpiringTime::Unit;

constexpr std::size_t mesNoOffset = 0x0A;
constexpr std::size_t dataOffset  = 0x0D;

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

} // namespace

TEST_CASE("AssistChannelExpiring shows hours with Para1 1 from one hour up")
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

TEST_CASE("AssistChannelExpiring shows minutes with Para1 0 under one hour")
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
    check(59, 0);
}

TEST_CASE("GP_SERV_COMMAND_MESSAGE with four parameters keeps all of them inside the packet")
{
    auto packet = GP_SERV_COMMAND_MESSAGE(59, 0, 0, 0, MsgStd::AssistChannelExpiring);
    CHECK(packet.ref<uint16>(mesNoOffset) == 317);
    CHECK(receivedData(packet) == "Para0 59 Para1 0 Para2 0 Para3 0");

    auto widest = GP_SERV_COMMAND_MESSAGE(4294967295U, 4294967295U, 4294967295U, 4294967295U, MsgStd::Compass);
    CHECK(receivedData(widest) == "Para0 4294967295 Para1 4294967295 Para2 4294967295 Para3 4294967295");
    CHECK(widest.getSize() % 4 == 0);
}

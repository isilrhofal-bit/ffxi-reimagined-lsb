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

// zoneutils::HasMogHouse decides where the Mog Garden's "Whence I came" can return a
// character to (MogHouseContainer::returnHome). It reads the zone files only.

#include "map/utils/zoneutils.h"

#include <catch2/catch_test_macros.hpp>

TEST_CASE("HasMogHouse: cities with a Mog House entrance", "[data][zone][moghouse]")
{
    REQUIRE(zoneutils::HasMogHouse(xi::ZoneId::SouthernSanDoria));  // zmr*
    REQUIRE(zoneutils::HasMogHouse(xi::ZoneId::SouthernSanDoriaS)); // zms*
    REQUIRE(zoneutils::HasMogHouse(xi::ZoneId::WesternAdoulin));    // zms*
    REQUIRE(zoneutils::HasMogHouse(xi::ZoneId::AhtUrhganWhitegate));
}

TEST_CASE("HasMogHouse: zones without one", "[data][zone][moghouse]")
{
    REQUIRE_FALSE(zoneutils::HasMogHouse(xi::ZoneId::WestRonfaure));
    REQUIRE_FALSE(zoneutils::HasMogHouse(xi::ZoneId::MogGarden));
    REQUIRE_FALSE(zoneutils::HasMogHouse(xi::ZoneId::ResidentialArea199));
}

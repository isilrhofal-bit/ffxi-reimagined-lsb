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

#pragma once

#include <common/cbasetypes.h>

#include <array>
#include <functional>
#include <map>

#include "data/enums/weather.h"

struct ZoneWeather
{
    xi::Weather normal;
    xi::Weather common;
    xi::Weather rare;

    ZoneWeather(xi::Weather normal, xi::Weather common, xi::Weather rare)
    : normal(normal)
    , common(common)
    , rare(rare)
    {
    }
};

//
// Owns a zone's weather state: the active weather, the timestamp it last
// changed, and the per-day probability table loaded from the database.
//
class WeatherContainer
{
public:
    auto current() const -> xi::Weather;
    auto changeTime() const -> uint32;
    void set(xi::Weather weather, uint32 changeTime);

    // A zone with 0 or 1 probability entries never cycles its weather.
    auto isStatic() const -> bool;

    // Build the probability table (called while loading the zone).
    void addEntry(uint16 day, ZoneWeather entry);

    // The probabilities in effect for the given day-of-cycle. Returns a zeroed
    // entry (which reads as xi::Weather::None) when no entry covers the day.
    auto entryForDay(uint16 day) const -> ZoneWeather;

    // Fog levels per Vana'diel hour, 0 to FogLevelMax (sql/zone_weather_fog.sql). A roll that
    // picks fog keeps it with chance level / FogLevelMax. Without a call, every hour is FogLevelMax.
    static constexpr uint8 FogLevelMax = 15;

    void setFogLevels(const std::array<uint8, 24>& levels);
    auto fogLevel(uint8 hour) const -> uint8;

    // Vana'diel hours from the start of the given hour until the next hour with fog level 0
    // begins, which is when fog that was kept must end. 0 when no hour has level 0.
    auto fogHoursLeft(uint8 hour) const -> uint8;

    // One weather roll for a day of the cycle and a Vana'diel hour. random(n) returns a number
    // in [0, n). The roll picks the rare weather below 15 of 100, the common one below 50, else
    // the normal one. A picked fog is kept when random(FogLevelMax) is below the hour's fog
    // level; otherwise the roll picks again among the day's weathers that are not fog, by
    // their weights (normal 50, common 35, rare 15), or None when all three are fog.
    auto select(uint16 day, uint8 hour, const std::function<uint32(uint32)>& random) const -> xi::Weather;

private:
    xi::Weather                   current_{}; // defaults to xi::Weather::None (0)
    uint32                        changeTime_{};
    std::map<uint16, ZoneWeather> probabilities_; // keyed by day-of-cycle
    std::array<uint8, 24>         fogLevels_ = []
    {
        std::array<uint8, 24> levels{};
        levels.fill(FogLevelMax);
        return levels;
    }();
};

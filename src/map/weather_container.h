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
#include <optional>
#include <string_view>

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

    static constexpr uint8 FogLevelMax = 15;

    // A zone's fog rule (sql/zone_weather_fog.sql): a level 0 to FogLevelMax per Vana'diel
    // hour, and how many Vana'diel minutes kept fog holds.
    struct FogRule
    {
        std::array<uint8, 24> levels;
        uint16                holdMin;
        uint16                holdMax;
    };

    // The rule from a zone_weather_fog row, or nullopt when the row is malformed (not 24 hex
    // digits, or holds that are not 1 <= holdMin <= holdMax). The caller then sets ClosedFog,
    // never fog at every hour.
    static auto parseFogRule(std::string_view hours, int32 holdMin, int32 holdMax) -> std::optional<FogRule>;

    // With a rule, a roll that picks fog keeps it with chance level / FogLevelMax, and kept fog
    // holds holdMin to holdMax minutes. Without one, LSB's fixed rule applies (legacyForcesFog).
    static constexpr FogRule ClosedFog{ {}, 1, 1 };

    void setFogRule(const FogRule& rule);
    auto fogRule() const -> const std::optional<FogRule>&;
    auto fogLevel(uint8 hour) const -> uint8;

    // LSB's fixed fog rule, for a zone without a fog rule: from 02:00 to 07:00 outside cities,
    // a weather below hot spell becomes fog until 07:00. Not when less than
    // LegacyFogMinMinutes remain before 07:00, so fog never holds for a moment only.
    static constexpr uint32 LegacyFogMinMinutes = 75;
    static auto             legacyForcesFog(uint32 minuteOfDay, xi::Weather selected, bool city) -> bool;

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
    std::optional<FogRule>        fogRule_;
};

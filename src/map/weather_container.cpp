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

#include "weather_container.h"

#include "data/enums/weather.h"

auto WeatherContainer::current() const -> xi::Weather
{
    return current_;
}

auto WeatherContainer::changeTime() const -> uint32
{
    return changeTime_;
}

void WeatherContainer::set(xi::Weather weather, uint32 changeTime)
{
    current_    = weather;
    changeTime_ = changeTime;
}

auto WeatherContainer::isStatic() const -> bool
{
    return probabilities_.empty() || probabilities_.size() == 1;
}

void WeatherContainer::addEntry(uint16 day, ZoneWeather entry)
{
    probabilities_.insert(std::make_pair(day, entry));
}

auto WeatherContainer::entryForDay(uint16 day) const -> ZoneWeather
{
    ZoneWeather entry(xi::Weather::None, xi::Weather::None, xi::Weather::None);
    for (const auto& [entryDay, probabilities] : probabilities_)
    {
        if (entryDay > day)
        {
            break;
        }
        entry = probabilities;
    }
    return entry;
}

void WeatherContainer::setFogLevels(const std::array<uint8, 24>& levels)
{
    fogLevels_ = levels;
}

auto WeatherContainer::fogLevel(const uint8 hour) const -> uint8
{
    return fogLevels_[hour % 24];
}

auto WeatherContainer::fogHoursLeft(const uint8 hour) const -> uint8
{
    for (uint8 ahead = 1; ahead <= 24; ahead++)
    {
        if (fogLevels_[(hour + ahead) % 24] == 0)
        {
            return ahead;
        }
    }

    return 0;
}

auto WeatherContainer::select(const uint16 day, const uint8 hour, const std::function<uint32(uint32)>& random) const -> xi::Weather
{
    const ZoneWeather entry = entryForDay(day);

    // 15% chance for rare weather, 35% chance for common weather, 50% chance for normal weather
    // * Percentages were generated from a 6 hour sample and rounded down to closest multiple of 5*
    const uint32      slotRoll = random(100);
    const xi::Weather picked   = [&]
    {
        if (slotRoll < 15)
        {
            return entry.rare;
        }

        if (slotRoll < 50)
        {
            return entry.common;
        }

        return entry.normal;
    }();

    if (picked != xi::Weather::Fog || random(FogLevelMax) < fogLevel(hour))
    {
        return picked;
    }

    const std::array<std::pair<xi::Weather, uint32>, 3> slots{ {
        { entry.normal, 50 },
        { entry.common, 35 },
        { entry.rare, 15 },
    } };

    uint32 total = 0;
    for (const auto& [weather, weight] : slots)
    {
        if (weather != xi::Weather::Fog)
        {
            total += weight;
        }
    }

    if (total == 0)
    {
        return xi::Weather::None;
    }

    uint32 reroll = random(total);
    for (const auto& [weather, weight] : slots)
    {
        if (weather == xi::Weather::Fog)
        {
            continue;
        }

        if (reroll < weight)
        {
            return weather;
        }

        reroll -= weight;
    }

    return xi::Weather::None;
}

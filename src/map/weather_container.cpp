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

auto WeatherContainer::parseFogRule(const std::string_view hours, const int32 holdMin, const int32 holdMax) -> std::optional<FogRule>
{
    FogRule rule{};
    if (hours.size() != rule.levels.size() || holdMin < 1 || holdMax < holdMin || holdMax > 0xFFFF)
    {
        return std::nullopt;
    }

    for (std::size_t hour = 0; hour < rule.levels.size(); hour++)
    {
        const char digit = hours[hour];
        if (digit >= '0' && digit <= '9')
        {
            rule.levels[hour] = static_cast<uint8>(digit - '0');
        }
        else if (digit >= 'a' && digit <= 'f')
        {
            rule.levels[hour] = static_cast<uint8>(digit - 'a' + 10);
        }
        else if (digit >= 'A' && digit <= 'F')
        {
            rule.levels[hour] = static_cast<uint8>(digit - 'A' + 10);
        }
        else
        {
            return std::nullopt;
        }
    }

    rule.holdMin = static_cast<uint16>(holdMin);
    rule.holdMax = static_cast<uint16>(holdMax);
    return rule;
}

void WeatherContainer::setFogRule(const FogRule& rule)
{
    fogRule_ = rule;
}

auto WeatherContainer::fogRule() const -> const std::optional<FogRule>&
{
    return fogRule_;
}

auto WeatherContainer::fogLevel(const uint8 hour) const -> uint8
{
    if (!fogRule_.has_value())
    {
        return FogLevelMax;
    }

    return fogRule_->levels[hour % 24];
}

auto WeatherContainer::legacyForcesFog(const uint32 minuteOfDay, const xi::Weather selected, const bool city) -> bool
{
    constexpr uint32 fogStart = 2 * 60;
    constexpr uint32 fogEnd   = 7 * 60;
    return !city && selected < xi::Weather::HotSpell && minuteOfDay >= fogStart && minuteOfDay + LegacyFogMinMinutes <= fogEnd;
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

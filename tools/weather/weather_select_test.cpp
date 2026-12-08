/*
  Standalone check of WeatherContainer::select and fogHoursLeft, without a database or the
  server. tools/weather/test_zone_weather.py builds and runs it.

  stdin, one case per line:  <normal> <common> <rare> <fog level for hour 0>
  stdout, per case:          <weather id>=<chance> ... (every outcome of every random number)

  It exits 1 when one of the fixed checks in main fails.
*/

#include "weather_container.h"

#include <cstdio>
#include <iostream>
#include <map>
#include <vector>

namespace
{

// Every sequence of random numbers select() can draw, each with its probability.
void enumerate(const WeatherContainer& weather, const std::vector<uint32>& prefix, const double chance, std::map<int, double>& out)
{
    std::size_t calls    = 0;
    uint32      nextMax  = 0;
    bool        needMore = false;

    const auto result = weather.select(0, 0, [&](const uint32 max) -> uint32
                                       {
                                           if (calls < prefix.size())
                                           {
                                               return prefix[calls++];
                                           }
                                           if (!needMore)
                                           {
                                               needMore = true;
                                               nextMax  = max;
                                           }
                                           calls++;
                                           return 0;
                                       });

    if (!needMore)
    {
        out[static_cast<int>(result)] += chance;
        return;
    }

    for (uint32 value = 0; value < nextMax; value++)
    {
        auto next = prefix;
        next.push_back(value);
        enumerate(weather, next, chance / nextMax, out);
    }
}

auto levelsFor(const uint8 hourZero) -> std::array<uint8, 24>
{
    std::array<uint8, 24> levels{};
    levels.fill(WeatherContainer::FogLevelMax);
    levels[0] = hourZero;
    return levels;
}

auto fixedChecks() -> int
{
    int failures = 0;

    WeatherContainer window;
    // Fog from 21:00 to 06:59, like Jeuno.
    std::array<uint8, 24> levels{};
    for (const uint8 hour : { 21, 22, 23, 0, 1, 2, 3, 4, 5, 6 })
    {
        levels[hour] = 15;
    }
    window.setFogLevels(levels);

    const std::map<uint8, uint8> expectedLeft{ { 21, 10 }, { 0, 7 }, { 6, 1 }, { 7, 1 }, { 20, 11 } };
    for (const auto& [hour, left] : expectedLeft)
    {
        if (window.fogHoursLeft(hour) != left)
        {
            std::fprintf(stderr, "fogHoursLeft(%u) = %u, expected %u\n", hour, window.fogHoursLeft(hour), left);
            failures++;
        }
    }

    WeatherContainer always;
    if (always.fogHoursLeft(5) != 0 || always.fogLevel(5) != WeatherContainer::FogLevelMax)
    {
        std::fprintf(stderr, "a zone without fog levels must allow fog at every hour\n");
        failures++;
    }

    // A fog day outside the fog hours: the roll picks fog (common), fog is not kept, and the
    // second pick lands on the rare weather (reroll 60 of 65: past normal's 50).
    WeatherContainer day;
    day.addEntry(0, ZoneWeather(xi::Weather::Sunshine, xi::Weather::Fog, xi::Weather::Rain));
    day.setFogLevels(levels);
    std::vector<uint32> draws{ 20, 0, 60 };
    std::vector<uint32> maxima;
    std::size_t         next   = 0;
    const auto          picked = day.select(0, 12, [&](const uint32 max) -> uint32
                                            {
                                       maxima.push_back(max);
                                       return draws[next++];
                                            });
    if (picked != xi::Weather::Rain || maxima != std::vector<uint32>{ 100, 15, 65 })
    {
        std::fprintf(stderr, "fog outside its hours: got weather %d\n", static_cast<int>(picked));
        failures++;
    }

    return failures;
}

} // namespace

auto main() -> int
{
    const int failures = fixedChecks();

    int normal = 0;
    int common = 0;
    int rare   = 0;
    int level  = 0;
    while (std::cin >> normal >> common >> rare >> level)
    {
        WeatherContainer weather;
        weather.addEntry(0, ZoneWeather(static_cast<xi::Weather>(normal), static_cast<xi::Weather>(common), static_cast<xi::Weather>(rare)));
        weather.setFogLevels(levelsFor(static_cast<uint8>(level)));

        std::map<int, double> out;
        enumerate(weather, {}, 1.0, out);
        for (const auto& [id, chance] : out)
        {
            std::printf("%d=%.12f ", id, chance);
        }
        std::printf("\n");
    }

    if (failures > 0)
    {
        return 1;
    }

    return 0;
}

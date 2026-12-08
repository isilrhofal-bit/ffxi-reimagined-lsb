/*
  Standalone check of WeatherContainer's weather roll and fog rules, without a database or the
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

auto check(const bool ok, const char* what) -> int
{
    if (ok)
    {
        return 0;
    }

    std::fprintf(stderr, "failed: %s\n", what);
    return 1;
}

auto fixedChecks() -> int
{
    int failures = 0;

    // Fog rows: hex digits in either case; anything malformed is refused (the zone then gets
    // WeatherContainer::ClosedFog).
    const auto upper = WeatherContainer::parseFogRule("FEDEFCB000000000000009BF", 149, 463);
    const auto lower = WeatherContainer::parseFogRule("fedefcb000000000000009bf", 149, 463);
    failures += check(upper.has_value() && lower.has_value() && upper->levels == lower->levels, "A-F and a-f read alike");
    failures += check(lower.has_value() && lower->levels[0] == 15 && lower->levels[7] == 0 && lower->levels[21] == 9 && lower->holdMin == 149 && lower->holdMax == 463,
                      "fog row values");
    failures += check(!WeatherContainer::parseFogRule("fedefcb00000000000000", 149, 463).has_value(), "short row refused");
    failures += check(!WeatherContainer::parseFogRule("fedefcb000000000000009bg", 149, 463).has_value(), "bad digit refused");
    failures += check(!WeatherContainer::parseFogRule("fedefcb000000000000009bf", 0, 463).has_value(), "hold_min 0 refused");
    failures += check(!WeatherContainer::parseFogRule("fedefcb000000000000009bf", 200, 100).has_value(), "hold_max < hold_min refused");

    WeatherContainer closed;
    closed.addEntry(0, ZoneWeather(xi::Weather::Fog, xi::Weather::Fog, xi::Weather::Sunshine));
    closed.setFogRule(WeatherContainer::ClosedFog);
    std::map<int, double> closedOut;
    enumerate(closed, {}, 1.0, closedOut);
    failures += check(closedOut.count(static_cast<int>(xi::Weather::Fog)) == 0, "a closed rule never keeps fog");

    // A zone without a rule: no gate on fog, and LSB's fixed rule decides.
    WeatherContainer legacy;
    failures += check(!legacy.fogRule().has_value() && legacy.fogLevel(5) == WeatherContainer::FogLevelMax, "no rule: no gate");
    failures += check(WeatherContainer::legacyForcesFog(2 * 60, xi::Weather::Sunshine, false), "02:00 outside a city forces fog");
    failures += check(WeatherContainer::legacyForcesFog(7 * 60 - 75, xi::Weather::Clouds, false), "75 minutes before 07:00 forces fog");
    failures += check(!WeatherContainer::legacyForcesFog(7 * 60 - 74, xi::Weather::Clouds, false), "under 75 minutes before 07:00: no fog");
    failures += check(!WeatherContainer::legacyForcesFog(2 * 60 - 1, xi::Weather::Sunshine, false), "01:59: no fog");
    failures += check(!WeatherContainer::legacyForcesFog(3 * 60, xi::Weather::Sunshine, true), "no fog in a city");
    failures += check(!WeatherContainer::legacyForcesFog(3 * 60, xi::Weather::HotSpell, false), "hot spell stays");

    // A fog day outside the fog hours: the roll picks fog (common), fog is not kept, and the
    // second pick lands on the rare weather (reroll 60 of 65: past normal's 50).
    WeatherContainer day;
    day.addEntry(0, ZoneWeather(xi::Weather::Sunshine, xi::Weather::Fog, xi::Weather::Rain));
    day.setFogRule(*lower);
    const std::vector<uint32> draws{ 20, 0, 60 };
    std::vector<uint32>       maxima;
    std::size_t               next   = 0;
    const auto                picked = day.select(0, 12, [&](const uint32 max) -> uint32
                                                  {
                                       maxima.push_back(max);
                                       return draws[next++];
                                                  });
    failures += check(picked == xi::Weather::Rain && maxima == std::vector<uint32>{ 100, 15, 65 }, "fog outside its hours picks again");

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
        WeatherContainer::FogRule rule{};
        rule.levels.fill(WeatherContainer::FogLevelMax);
        rule.levels[0] = static_cast<uint8>(level);
        rule.holdMin   = 100;
        rule.holdMax   = 200;
        weather.setFogRule(rule);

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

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

// Tests of the modules/local persistence modules that need no map server and
// no database:
// - the Lua suites, run in a Lua state of their own with a small describe/it
//   runner. They are the same files the Lua test engine runs:
//     scripts/tests/modules/timed_nm_respawn_persistence.lua
//     scripts/tests/modules/guild_shop_persistence.lua
//   Paths are relative to the repository root, where xi_test runs.
// - the write queue and retry rule of the guild shop C++ module.

#include "modules/local/cpp/guild_shop_persistence_rows.h"

#include <catch2/catch_test_macros.hpp>

#include <fmt/format.h>
#include <sol/sol.hpp>

#include <cstddef>
#include <string>
#include <vector>

namespace
{

// describe/it/before_each/after_each as the suites use them. Nested describe
// blocks inherit the hooks of their parents. Each test's error is recorded and
// the next test still runs.
constexpr auto kRunner = R"lua(
local suites, stack, results = {}, {}, { passed = 0, failed = {} }

describe = function(name, fn)
    local parent = stack[#stack]
    local node   = { name = name, children = {}, before = {}, after = {} }
    table.insert(parent and parent.children or suites, node)
    table.insert(stack, node)
    fn()
    table.remove(stack)
end

it = function(name, fn)
    table.insert(stack[#stack].children, { name = name, fn = fn, test = true })
end

before_each = function(fn)
    table.insert(stack[#stack].before, fn)
end

after_each = function(fn)
    table.insert(stack[#stack].after, fn)
end

local function run(node, path, befores, afters)
    local before = {}
    for _, f in ipairs(befores) do before[#before + 1] = f end
    for _, f in ipairs(node.before) do before[#before + 1] = f end

    local after = {}
    for _, f in ipairs(node.after) do after[#after + 1] = f end
    for _, f in ipairs(afters) do after[#after + 1] = f end

    for _, child in ipairs(node.children) do
        local name = string.format('%s > %s', path, child.name)
        if child.test then
            local ok, err = pcall(function()
                for _, f in ipairs(before) do f() end
                child.fn()
            end)

            for _, f in ipairs(after) do
                local afterOk, afterErr = pcall(f)
                if ok and not afterOk then
                    ok, err = afterOk, afterErr
                end
            end

            if ok then
                results.passed = results.passed + 1
            else
                table.insert(results.failed, string.format('%s: %s', name, tostring(err)))
            end
        else
            run(child, name, before, after)
        end
    end
end

runSuites = function()
    for _, suite in ipairs(suites) do
        run(suite, suite.name, {}, {})
    end

    return results.passed, results.failed
end
)lua";

struct SuiteResult
{
    std::size_t              passed = 0;
    std::vector<std::string> failed;
};

// Loads `setup`, then the suite file, then runs every test in it.
auto runSuite(const std::string& setup, const std::string& suiteFile) -> SuiteResult
{
    sol::state lua;
    lua.open_libraries(sol::lib::base,
                       sol::lib::package,
                       sol::lib::string,
                       sol::lib::table,
                       sol::lib::math,
                       sol::lib::os,
                       sol::lib::debug,
                       sol::lib::bit32,
                       sol::lib::jit);

    SuiteResult result;

    for (const auto& [chunk, name] : { std::pair{ std::string(kRunner), std::string("runner") },
                                       std::pair{ setup, std::string("setup") } })
    {
        const auto loaded = lua.safe_script(chunk, sol::script_pass_on_error, name);
        if (!loaded.valid())
        {
            const sol::error err = loaded;
            result.failed.emplace_back(fmt::format("{}: {}", name, err.what()));
            return result;
        }
    }

    const auto suite = lua.safe_script_file(suiteFile, sol::script_pass_on_error);
    if (!suite.valid())
    {
        const sol::error err = suite;
        result.failed.emplace_back(fmt::format("{}: {}", suiteFile, err.what()));
        return result;
    }

    const sol::protected_function runSuites = lua["runSuites"];
    const auto                    ran       = runSuites();
    if (!ran.valid())
    {
        const sol::error err = ran;
        result.failed.emplace_back(fmt::format("runSuites: {}", err.what()));
        return result;
    }

    result.passed           = ran.get<std::size_t>(0);
    const sol::table failed = ran.get<sol::table>(1);
    for (std::size_t i = 1; i <= failed.size(); ++i)
    {
        result.failed.emplace_back(failed.get<std::string>(i));
    }

    return result;
}

void requireAllPassed(const SuiteResult& result, const std::size_t expected)
{
    for (const auto& failure : result.failed)
    {
        FAIL_CHECK(failure);
    }

    // The exact count proves every test was registered and ran, not only that none failed.
    CHECK(result.failed.empty());
    CHECK(result.passed == expected);
}

} // namespace

TEST_CASE("timed NM respawn persistence module passes its Lua suite", "[modules][local]")
{
    // The suite builds its own world: it loads module_utils.lua, the module and the
    // real mob and zone scripts into sandboxed environments with mocked engine calls.
    const auto result = runSuite("package.path = string.format('./?.lua;%s', package.path)", "scripts/tests/modules/timed_nm_respawn_persistence.lua");

    requireAllPassed(result, 172);
}

TEST_CASE("guild shop persistence helper passes its Lua suite", "[modules][local]")
{
    // The real shop config and shop logic, with the two engine calls the restore
    // roll makes replaced: the Vana'diel day, and the item base price used for sell prices.
    constexpr auto setup = R"lua(
        package.path = string.format('./?.lua;%s', package.path)

        xi = { settings = { main = {} } }

        VanadielUniqueDay = function()
            return 1000
        end

        GetReadOnlyItem = function()
            return
            {
                getBasePrice = function()
                    return 100
                end,
            }
        end

        require('scripts/enum/item')
        require('scripts/enum/day')
        require('scripts/data/guild_shops')
        require('modules/local/lua/guild_shop_persistence')
    )lua";

    const auto result = runSuite(setup, "scripts/tests/modules/guild_shop_persistence.lua");

    requireAllPassed(result, 6);
}

TEST_CASE("guild shop pending rows keep one row per shop item, the newest", "[modules][local]")
{
    using guildShopPersistence::PendingRows;
    using guildShopPersistence::ShopRow;

    PendingRows pending;
    CHECK(pending.empty());

    // A write that keeps failing while one item's stock changes every tick.
    for (uint16 stock = 10; stock > 0; --stock)
    {
        pending.add(ShopRow{ .shop = "Kamilah", .itemId = 640, .stock = stock, .lastRoll = 7 });
    }

    pending.add(ShopRow{ .shop = "Kamilah", .itemId = 643, .stock = 3, .lastRoll = 7 });
    pending.add(ShopRow{ .shop = "Amulya", .itemId = 640, .stock = 9, .lastRoll = 7 });

    // A roll after the stock changes: the row of the new day replaces the old one.
    pending.add(ShopRow{ .shop = "Kamilah", .itemId = 640, .stock = 20, .buyPrice = 150, .lastRoll = 8 });

    REQUIRE(pending.size() == 3);

    const auto rows = pending.rows();
    REQUIRE(rows.size() == 3);
    CHECK(rows[0].shop == "Amulya");
    CHECK(rows[0].stock == 9);
    CHECK(rows[1].shop == "Kamilah");
    CHECK(rows[1].itemId == 640);
    CHECK(rows[1].stock == 20);
    CHECK(rows[1].buyPrice == 150);
    CHECK(rows[1].lastRoll == 8);
    CHECK(rows[2].itemId == 643);
    CHECK(rows[2].stock == 3);

    pending.clear();
    CHECK(pending.empty());
}

TEST_CASE("guild shop writes back off after failures and stop after too many in a row", "[modules][local]")
{
    using guildShopPersistence::WriteBackoff;

    // Runs ticks until the next attempt and returns how many ticks were skipped.
    const auto skippedTicks = [](WriteBackoff& backoff)
    {
        uint32 skipped = 0;
        while (!backoff.shouldAttempt())
        {
            ++skipped;
            REQUIRE(skipped <= WriteBackoff::kMaxWaitTicks);
        }

        return skipped;
    };

    SECTION("the waits double up to the cap, and the last failure gives up")
    {
        WriteBackoff backoff;
        CHECK(skippedTicks(backoff) == 0);

        const std::vector<uint32> expected = { 1, 2, 4, 8, 16, 32, 64 };
        for (const auto wait : expected)
        {
            CHECK_FALSE(backoff.onFailure());
            CHECK(skippedTicks(backoff) == wait);
        }

        CHECK(backoff.failures() == WriteBackoff::kMaxFailures - 1);
        CHECK(backoff.onFailure());
    }

    SECTION("a success resets the count and the wait")
    {
        WriteBackoff backoff;
        for (uint32 i = 0; i < WriteBackoff::kMaxFailures - 1; ++i)
        {
            CHECK_FALSE(backoff.onFailure());
            skippedTicks(backoff);
        }

        backoff.onSuccess();
        CHECK(backoff.failures() == 0);
        CHECK(skippedTicks(backoff) == 0);

        // The count starts over: one failure waits one tick and does not give up.
        CHECK_FALSE(backoff.onFailure());
        CHECK(skippedTicks(backoff) == 1);
    }
}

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

// Runs the Lua suites of the modules/local persistence modules in a Lua state
// of their own, with a small describe/it runner, so they need no map server
// and no database. The suites are the same files the Lua test engine runs:
//   scripts/tests/modules/timed_nm_respawn_persistence.lua
//   scripts/tests/modules/guild_shop_persistence.lua
// Paths are relative to the repository root, where xi_test runs.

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
        local name = path .. ' > ' .. child.name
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
                table.insert(results.failed, name .. ': ' .. tostring(err))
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
    const auto result = runSuite("package.path = './?.lua;' .. package.path", "scripts/tests/modules/timed_nm_respawn_persistence.lua");

    requireAllPassed(result, 167);
}

TEST_CASE("guild shop persistence helper passes its Lua suite", "[modules][local]")
{
    // The real shop config and shop logic, with the two engine calls the restore
    // roll makes replaced: the Vana'diel day, and the item base price used for sell prices.
    constexpr auto setup = R"lua(
        package.path = './?.lua;' .. package.path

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

    requireAllPassed(result, 5);
}

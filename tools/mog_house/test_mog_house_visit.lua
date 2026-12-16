-----------------------------------
-- Mog House visit script tests, without the map server or the database.
--
-- Run from the repository root:
--   luajit tools/mog_house/test_mog_house_visit.lua
--
-- Loads the real scripts/globals/moghouse.lua, scripts/globals/interaction/hidden_quest.lua and
-- scripts/quests/hiddenQuests/Moghouse_Exposition.lua with stand-ins for the core, and checks that the
-- owner's intros (events 30000 and 30001) are offered only in the character's own Mog House: retail plays
-- no event when a visitor enters another character's house (Mogsafe captures qluD0jCYUT4J and
-- Ir_1Qs3i_i28).
-----------------------------------

package.path = './?.lua;' .. package.path

-- Modules the scripts require that these checks do not use.
for _, name in ipairs({ 'scripts/globals/npc_util', 'scripts/globals/quests' }) do
    package.loaded[name] = true
end

xi = {}
dofile('scripts/enum/zone.codegen.lua')
dofile('scripts/enum/nation.codegen.lua')
dofile('scripts/enum/mog_house.codegen.lua')

function printf(...) end

dofile('scripts/globals/moghouse.lua')
require('scripts/globals/interaction/hidden_quest')
local quest = dofile('scripts/quests/hiddenQuests/Moghouse_Exposition.lua')

-- A character in a Mog House of zone, as the owner (OWN) or as a visitor (VISITING), with the quest vars.
local function player(zone, nation, kind, vars)
    return
    {
        inMogHouse = function(_, asked)
            asked = asked or xi.mogHouse.ANY
            return asked == xi.mogHouse.ANY or asked == kind
        end,

        getZoneID = function()
            return zone
        end,

        getNation = function()
            return nation
        end,

        getVar = function(_, name)
            return vars[name] or 0
        end,
    }
end

local failures = 0
local function check(condition, what)
    if not condition then
        failures = failures + 1
        print('FAIL ' .. what)
    else
        print('ok   ' .. what)
    end
end

local notSeen = { ['HQuest[moghouseExpo]notSeen'] = 1 }
local oNation = { ['HQuest[moghouseExpo]oNation'] = 1 }
local bastok  = xi.zone.BASTOK_MINES
local jeuno   = xi.zone.LOWER_JEUNO

check(xi.moghouse.inMogHouseInHomeNation(player(bastok, xi.nation.BASTOK, xi.mogHouse.OWN, {})),
    'the owner in a home-nation house is in its own house in its home nation')
check(not xi.moghouse.inMogHouseInHomeNation(player(bastok, xi.nation.BASTOK, xi.mogHouse.VISITING, {})),
    'a visitor of its own nation is not')

check(quest.sections[1].check(player(bastok, xi.nation.BASTOK, xi.mogHouse.OWN, notSeen)),
    'event 30000 plays for the owner who has not seen it')
check(not quest.sections[1].check(player(bastok, xi.nation.BASTOK, xi.mogHouse.VISITING, notSeen)),
    'event 30000 does not play for a visitor who has not seen it')

check(quest.sections[2].check(player(jeuno, xi.nation.BASTOK, xi.mogHouse.OWN, oNation)),
    'event 30001 is offered in the own house outside the home nation')
check(not quest.sections[2].check(player(jeuno, xi.nation.BASTOK, xi.mogHouse.VISITING, oNation)),
    'event 30001 is not offered to a visitor outside its home nation')
check(not quest.sections[2].check(player(bastok, xi.nation.WINDURST, xi.mogHouse.VISITING, oNation)),
    'event 30001 is not offered to a visitor in another nation\'s house')

if failures > 0 then
    print(string.format('%d failed', failures))
    os.exit(1)
end

print('all passed')

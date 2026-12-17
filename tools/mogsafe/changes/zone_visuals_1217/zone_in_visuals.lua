-----------------------------------
-- Runs the zone-in functions of real Zone.lua files, without the map server or the database,
-- and prints each player:entityVisualPacket() call as a tab-separated line:
--   <zone id> <visual id> <entity>
-- where <entity> is "player" when the call passes the player, "none" when it passes nothing
-- (the packet's caster and target ids are then 0, see 0x039_mapschedulor.cpp), and "other"
-- for anything else.
--
-- The zone-in functions are afterZoneIn, and onInstanceZoneIn for an instance zone (Nyzul
-- Isle), which LSB calls in its place.
--
-- With no arguments it runs Pso'Xja (9), The Shrouded Maw (10) and Full Moon Fountain (170).
-- Arguments name other zones as <zone id>=<script>, or <zone id>:moghouse=<script> for a zone-in
-- into the zone's Mog House (player:inMogHouse() true); <zone id> is then printed as given:
--   luajit tools/mogsafe/changes/zone_visuals_1217/zone_in_visuals.lua
--   luajit tools/mogsafe/changes/zone_visuals_1217/zone_in_visuals.lua 35=scripts/zones/The_Garden_of_RuHmet/Zone.lua
--
-- test_zone_visuals.py (and ../zone_visuals_all_1217/test_zone_visuals_all.py) run it from the
-- repository root and compare the lines with the retail zone-ins of their evidence.jsonl.
-----------------------------------

-- A table that answers every missing key with another such table, for the globals a zone
-- script reads when it loads (xi.zone.X, zones[...], ID.npc.X) and for the modules it
-- requires. The zone-in functions under test only send visuals, so none of these values is
-- used by them.
local function anything()
    return setmetatable({}, { __index = function(t, key)
        local value = anything()
        rawset(t, key, value)
        return value
    end })
end

xi = anything()
xi.settings = { main = { ENABLE_COP_ZONE_CAP = 0 } }
xi.effect = { LEVEL_RESTRICTION = 143 }
zones = anything()
require = function(name)
    return anything()
end

local targets = {}
if #arg == 0 then
    targets =
    {
        { id = '9',   script = 'scripts/zones/PsoXja/Zone.lua' },
        { id = '10',  script = 'scripts/zones/The_Shrouded_Maw/Zone.lua' },
        { id = '170', script = 'scripts/zones/Full_Moon_Fountain/Zone.lua' },
    }
else
    for _, argument in ipairs(arg) do
        local id, script = argument:match('^(%d+[:%a]*)=(.+)$')
        table.insert(targets, { id = id, script = script, moghouse = id:find(':moghouse') ~= nil })
    end
end

for _, zone in ipairs(targets) do
    local zoneObject = dofile(zone.script)
    local player = {}

    function player:entityVisualPacket(command, entity)
        local who = 'other'
        if entity == nil then
            who = 'none'
        elseif entity == self then
            who = 'player'
        end

        print(string.format('%s\t%s\t%s', zone.id, command, who))
    end

    function player:getCharVar(name)
        return 0
    end

    function player:addStatusEffect(effect, params)
    end

    function player:addListener(event, name, func)
    end

    function player:getInstance()
        return anything()
    end

    function player:inMogHouse()
        return zone.moghouse == true
    end

    function player:getPos()
        return { x = 1, y = 1, z = 1, rot = 0 }
    end

    if zoneObject.onInstanceZoneIn then
        zoneObject.onInstanceZoneIn(player, anything())
    elseif zoneObject.afterZoneIn then
        zoneObject.afterZoneIn(player)
    end
end

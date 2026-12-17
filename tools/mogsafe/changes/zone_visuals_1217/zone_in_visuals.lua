-----------------------------------
-- Runs afterZoneIn of the real Zone.lua of Pso'Xja (9), The Shrouded Maw (10) and Full Moon
-- Fountain (170), without the map server or the database, and prints each
-- player:entityVisualPacket() call as a tab-separated line:
--   <zone id> <visual id> <entity>
-- where <entity> is "player" when the call passes the player, "none" when it passes nothing
-- (the packet's caster and target ids are then 0, see 0x039_mapschedulor.cpp), and "other"
-- for anything else.
--
-- test_zone_visuals.py runs it from the repository root and compares the lines with the
-- retail zone-ins in evidence.jsonl:
--   luajit tools/mogsafe/changes/zone_visuals_1217/zone_in_visuals.lua
-----------------------------------

xi = {}
xi.settings = { main = { ENABLE_COP_ZONE_CAP = 0 } }
xi.effect = { LEVEL_RESTRICTION = 143 }

local zones =
{
    { id = 9,   script = 'scripts/zones/PsoXja/Zone.lua' },
    { id = 10,  script = 'scripts/zones/The_Shrouded_Maw/Zone.lua' },
    { id = 170, script = 'scripts/zones/Full_Moon_Fountain/Zone.lua' },
}

for _, zone in ipairs(zones) do
    local zoneObject = dofile(zone.script)
    local player = {}

    function player:entityVisualPacket(command, entity)
        local who = 'other'
        if entity == nil then
            who = 'none'
        elseif entity == self then
            who = 'player'
        end

        print(string.format('%d\t%s\t%s', zone.id, command, who))
    end

    function player:getCharVar(name)
        return 0
    end

    function player:addStatusEffect(effect, params)
    end

    if zoneObject.afterZoneIn then
        zoneObject.afterZoneIn(player)
    end
end

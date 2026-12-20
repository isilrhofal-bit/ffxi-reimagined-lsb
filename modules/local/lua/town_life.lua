-----------------------------------
-- Town life: people in the towns (first step of the living world).
-- The ambient crowds are ported from XI: Forever Offline by Hurami89
-- (https://github.com/Hurami89/xi-forever-offline-server, commit bbda0afa46, modules/custom/lua/crowds.lua,
-- nav_guard.lua, crowds_data.lua, gates_data.lua). GPL-3.0, the same as this project. Families, children
-- at play, the day by Vana'diel hour and the roles that cross areas are this server's own.
--
-- Switch: main.TOWN_LIFE (settings/default/main.lua), off by default; this server turns it on with
-- XI_MAIN_TOWN_LIFE in docker-compose.local.yml. The areas with town life are those in
-- modules/local/lua/town_life/towns.lua (Southern, Northern and Port San d'Oria for now).
-- The people give no messages, start no events and are not quest givers.
--
-- GM command: !townlife [status|on|off|reload]   on and off last until the server restarts.
-----------------------------------
require('modules/module_utils')
-----------------------------------
local engine = require('modules/local/lua/town_life/engine')

local m = Module:new('town_life')

engine.setup()

m:addOverride('xi.player.onGameIn', function(player, firstLogin, zoning)
    local result = super(player, firstLogin, zoning)
    engine.onPlayerIn(player)
    return result
end)

-- The town areas get what stands in them as navmesh blockers (engine.lua rebuildNav): when the server
-- checks the seasonal events at start, and again whenever that check shows or removes an event's
-- decorations (daily). Each area's plan (engine.tick) hands them over again, so a failed bake is retried.
m:addOverride('xi.events.handler.checkSeasonalEvents', function()
    local result = super()
    engine.rebuildNav()
    return result
end)

local townLifeCommand = {}

townLifeCommand.cmdprops =
{
    permission = 1,
    parameters = 's',
}

townLifeCommand.onTrigger = function(player, action)
    local zone   = player:getZone()
    local zoneId = player:getZoneID()
    local text
    action = string.lower(action or '')
    if action == 'off' then
        engine.setForcedOff(true)
        text = string.format('Off until the server restarts. Removed %d.', engine.removeAll())
        engine.rebuildNav()
    elseif action == 'on' then
        engine.setForcedOff(false)
        engine.rebuildNav()
        text = string.format('On if the setting is on. %s', engine.status(zoneId))
        engine.onPlayerIn(player)
    elseif action == 'reload' then
        local removed = engine.despawnAll(zoneId)
        local made    = engine.tick(zone, true)
        text = string.format('Rebuilt this area: removed %d, made %d.', removed, made)
    elseif engine.hasTown(zoneId) then
        text = engine.status(zoneId)
    else
        text = 'No town life in this area.'
    end

    player:printToPlayer(string.format('[Town life] %s', text), xi.msg.channel.SYSTEM_3)
end

xi.module.registerCommand('townlife', townLifeCommand)

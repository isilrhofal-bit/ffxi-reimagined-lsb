-----------------------------------
-- Zone: Arrapago_Reef (54)
-----------------------------------
---@type TZone
local zoneObject = {}

local function applyDeathListener(player)
    player:addListener('DEATH', 'LAMIA_19_TRIGGER', function(playerArg)
        local ID = zones[xi.zone.ARRAPAGO_REEF]

        -- Early return: No mob object.
        local mob = GetMobByID(ID.mob.LAMIA_NO19)
        if not mob then
            return
        end

        -- Early return: Mob isn't spawned.
        if not mob:isSpawned() then
            return
        end

        -- Early return: Mob is already triggered and aggresive.
        if mob:getLocalVar('state') ~= 0 then
            return
        end

        -- Early return: Player is too far away from mob.
        if mob:checkDistance(playerArg) > 15 then
            return
        end

        -- Early return: No zone object.
        local zone = mob:getZone()
        if not zone then
            return
        end

        -- Send message.
        local players = zone:getPlayers()
        for _, person in pairs(players) do
            if person:checkDistance(playerArg) <= 30 then
                person:messageSpecial(ID.text.FOREBODING)
            end
        end

        -- Early return: Doesn't get triggered. 80% chance she answers it (estimate from current captures; needs more data for a precise rate)
        if math.randomInt(1, 100) > 80 then
            return
        end

        -- Handle local variables.
        mob:setLocalVar('state', 1)
        mob:setLocalVar('appearTime', GetSystemTime())

        mob:clearPath()
        mob:setMobMod(xi.mobMod.NO_MOVE, 1)
        mob:setPos(playerArg:getXPos(), playerArg:getYPos(), playerArg:getZPos())

        mob:setStatus(xi.status.UPDATE)
        mob:hideHP(false)
        mob:hideName(false)
        mob:setUntargetable(false)

        -- While visible she is always aggressive and has true sight
        mob:setAggressive(true)
        mob:setMobMod(xi.mobMod.ALWAYS_AGGRO, 1)
        mob:setMobMod(xi.mobMod.DETECTION, xi.detects.SIGHT)
        mob:setTrueDetection(true)
    end)
end

zoneObject.onInitialize = function(zone)
    zone:registerCuboidTriggerArea(1, -462, -4, -420, -455, -1, -392) -- approach the Cutter
end

zoneObject.onZoneIn = function(player, prevZone)
    local cs = -1

    if
        player:getXPos() == 0 and
        player:getYPos() == 0 and
        player:getZPos() == 0
    then
        player:setPos(-456, -3, -405, 64)
    end

    if prevZone == xi.zone.ILRUSI_ATOLL then
        player:setPos(9.304, -7.377, 620.133, 0)
    end

    return cs
end

zoneObject.afterZoneIn = function(player)
    player:entityVisualPacket('1pb1')
    player:entityVisualPacket('2pb1')

    applyDeathListener(player)
end

zoneObject.onZoneOut = function(player)
    player:removeListener('LAMIA_19_TRIGGER')
end

zoneObject.onTriggerAreaEnter = function(player, triggerArea)
end

zoneObject.onGameDay = function()
    xi.apkallu.updateHate(xi.zone.ARRAPAGO_REEF, -3)
end

zoneObject.onEventUpdate = function(player, csid, option, npc)
end

zoneObject.onEventFinish = function(player, csid, option, npc)
    -- Retail sends the zone-in visuals again, with ids 0, when the character's event 13 (the zone-in
    -- cutscene of Prevalence of Pirates) ends with option 0, and when event 15 (Testing the Waters)
    -- ends with option 1; after no other event or option of the zone
    -- (tools/mogsafe/changes/event_visuals_1217). Event 15's mission handler asks for the zone
    -- change to Talacca Cove before this runs; the visuals still go out, in the reply to the
    -- client's 0x05B, before the zone tick clears what is left (see zone_in_visuals.lua, step 4).
    if
        (csid == 13 and option == 0) or
        (csid == 15 and option == 1)
    then
        player:entityVisualPacket('1pb1')
        player:entityVisualPacket('2pb1')
    end

    -- Enter instance: Illrusi Atoll
    if csid == 108 then
        player:setPos(0, 0, 0, 0, 55)

    -- Party member entry cutscene, shared by Black Coffin and Ilrusi assaults.
    elseif csid == 222 then
        -- Only zone the player here for Black Coffin (The Ashu Talif).
        -- Ilrusi assault members are teleported by the leader's confirm event (xi.instance.onEventFinish);
        -- zoning them here too caused a double teleport to the wrong destination.
        local instance = player:getInstance()
        if instance and instance:getZone():getID() == xi.zone.THE_ASHU_TALIF then
            player:setPos(0, 0, 0, 0, xi.zone.THE_ASHU_TALIF)
        end
    end
end

return zoneObject

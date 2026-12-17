-----------------------------------
-- Zone: Ranguemont Pass (166)
-----------------------------------
local ID = zones[xi.zone.RANGUEMONT_PASS]
-----------------------------------
---@type TZone
local zoneObject = {}

zoneObject.onInitialize = function(zone)
    -- Pick a random Taisaijin PH and set its do not disturb time
    local offset      = math.randomInt(1, 3)
    local taisaijinPH = GetMobByID(ID.mob.TAISAIJIN - offset)
    if not taisaijinPH then
        return
    end

    taisaijinPH:setLocalVar('timeToGrow', GetSystemTime() + math.randomInt(86400, 259200)) -- 1 to 3 days
    taisaijinPH:setLocalVar('phIndex', offset)
end

zoneObject.onConquestUpdate = function(zone, updatetype, influence, owner, ranking, isConquestAlliance)
    xi.conquest.onConquestUpdate(zone, updatetype, influence, owner, ranking, isConquestAlliance)
end

zoneObject.onZoneIn = function(player, prevZone)
    local cs = -1

    if
        player:getXPos() == 0 and
        player:getYPos() == 0 and
        player:getZPos() == 0
    then
        player:setPos(302.778, -68.131, 257.759, 137)
    end

    return cs
end

-- Retail sends fust on the character at every zone-in, from every entry, to the character and
-- to the characters near it (tools/mogsafe/changes/zone_visuals_ranguemont_1217), 399 to 569 ms
-- after the client's 0x00C (GAMEOK), a median 491 (tools/mogsafe/changes/visual_timing_1217). The
-- server sends only in reply to the client's datagrams, which come about every 260 ms, and runs a
-- character's timers when one arrives (MapNetworking::parse). So the fust goes in the reply to the
-- first datagram the client sends 200 ms or more after its 0x00C. With the client's datagrams and
-- round trips of retail's 70 zone-ins, that reaches the client 399 to 644 ms after the 0x00C, a
-- median 424.5, 69 of 70 within retail's range. Any delay from 150 to 240 ms gives the same; one of
-- 250 ms or more misses that datagram in some zone-ins and waits for the next (up to 722 ms).
zoneObject.onGameOk = function(player)
    player:timer(200, function(playerArg)
        playerArg:entityVisualPacketInRange('fust')
    end)
end

zoneObject.onTriggerAreaEnter = function(player, triggerArea)
end

zoneObject.onEventUpdate = function(player, csid, option, npc)
end

zoneObject.onEventFinish = function(player, csid, option, npc)
end

return zoneObject

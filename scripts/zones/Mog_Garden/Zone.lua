-----------------------------------
-- Zone: Mog Garden (280)
-----------------------------------
---@type TZone
local zoneObject = {}

zoneObject.onInitialize = function(zone)
    xi.mog_garden.onInitialize(zone)
end

zoneObject.onZoneIn = function(player, prevZone)
    if
        player:getXPos() == 0 and
        player:getYPos() == 0 and
        player:getZPos() == 0
    then
        -- Retail 0x00A on arrival from the Mog House (capture 2026-12-10): x 2.517, heading 207.
        player:setPos(2.517, 0.452, -5.068, 207)
    end

    return xi.mog_garden.onZoneIn(player, prevZone)
end

zoneObject.onTriggerAreaEnter = function(player, triggerArea)
    xi.mog_garden.onTriggerAreaEnter(player, triggerArea)
end

zoneObject.onEventUpdate = function(player, csid, option, npc)
    return xi.mog_garden.onEventUpdate(player, csid, option, npc)
end

zoneObject.onEventFinish = function(player, csid, option, npc)
    xi.mog_garden.onEventFinish(player, csid, option, npc)
end

return zoneObject

-----------------------------------
-- Area: Mog Garden
--  NPC: Coastal Fishing Net
-- !zone 280
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    xi.mog_garden.catchOnTrigger(player, npc)
end

entity.onEventUpdate = function(player, csid, option, npc)
    xi.mog_garden.catchOnEventUpdate(player, csid, option, npc)
end

entity.onEventFinish = function(player, csid, option, npc)
    xi.mog_garden.catchOnEventFinish(player, csid, option, npc)
end

return entity

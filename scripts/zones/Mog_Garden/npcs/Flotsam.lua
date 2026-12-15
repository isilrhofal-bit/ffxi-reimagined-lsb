-----------------------------------
-- Area: Mog Garden
--  NPC: Flotsam
-- !zone 280
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    xi.mog_garden.flotsamOnTrigger(player, npc)
end

entity.onEventUpdate = function(player, csid, option, npc)
    xi.mog_garden.flotsamOnEventUpdate(player, csid, option, npc)
end

return entity

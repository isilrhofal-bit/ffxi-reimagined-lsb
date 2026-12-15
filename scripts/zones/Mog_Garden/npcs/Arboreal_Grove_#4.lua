-----------------------------------
-- Area: Mog Garden
--  NPC: Arboreal Grove #4
-- !zone 280
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    xi.mog_garden.harvestOnTrigger(player, npc)
end

entity.onEventUpdate = function(player, csid, option, npc)
    xi.mog_garden.harvestOnEventUpdate(player, csid, option, npc)
end

return entity

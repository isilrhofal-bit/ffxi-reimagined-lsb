-----------------------------------
-- Area: Mog Garden
--  NPC: Garden Strongbox
-- !zone 280
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    xi.mog_garden.strongboxOnTrigger(player, npc)
end

entity.onEventUpdate = function(player, csid, option, npc)
    xi.mog_garden.strongboxOnEventUpdate(player, csid, option, npc)
end

return entity

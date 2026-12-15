-----------------------------------
-- Area: Mog Garden
--  NPC: Garden Furrow #3
-- !zone 280
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrade = function(player, npc, trade)
    xi.mog_garden.furrowOnTrade(player, npc, trade)
end

entity.onTrigger = function(player, npc)
    xi.mog_garden.furrowOnTrigger(player, npc)
end

entity.onEventUpdate = function(player, csid, option, npc)
    xi.mog_garden.furrowOnEventUpdate(player, csid, option, npc)
end

entity.onEventFinish = function(player, csid, option, npc)
    xi.mog_garden.furrowOnEventFinish(player, csid, option, npc)
end

return entity

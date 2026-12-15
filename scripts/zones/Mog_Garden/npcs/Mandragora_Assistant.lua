-----------------------------------
-- Area: Mog Garden
--  NPC: Mandragora Assistant
-- !zone 280
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    xi.mog_garden.mandragoraOnTrigger(player, npc)
end

entity.onEventUpdate = function(player, csid, option, npc)
    xi.mog_garden.mandragoraOnEventUpdate(player, csid, option, npc)
end

return entity

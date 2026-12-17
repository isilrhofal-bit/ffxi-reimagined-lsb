-----------------------------------
-- Fixture of test_event_visuals.py: an NPC without onEventFinish, so the server runs the zone's.
-----------------------------------
local entity = {}

entity.onTrigger = function(player, npc)
end

return entity

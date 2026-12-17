-----------------------------------
-- Fixture of test_event_visuals.py: an NPC with its own onEventFinish, which the server runs in
-- place of the zone's.
-----------------------------------
local entity = {}

entity.onEventFinish = function(player, csid, option, npc)
    player:entityVisualPacket(string.format('n%03d', csid), npc)
end

return entity

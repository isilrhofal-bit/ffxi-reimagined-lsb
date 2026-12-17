-----------------------------------
-- Fixture of test_event_visuals.py: a zone whose onEventFinish sends one visual on ends.
-----------------------------------
local zoneObject = {}

zoneObject.onEventFinish = function(player, csid, option, npc)
    player:entityVisualPacket(string.format('z%03d', option), player)
end

return zoneObject

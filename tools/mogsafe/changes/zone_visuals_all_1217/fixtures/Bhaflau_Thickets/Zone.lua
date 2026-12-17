-----------------------------------
-- Fixture for test_zone_visuals_all.py: a zone script in a zone that is not an instance zone
-- (the directory name makes zone_in_visuals.lua read data/zones/bhaflau_thickets/zone.yaml).
-- Each zone-in function sends one visual, so the output shows which the harness calls and in
-- what order.
-----------------------------------
local zoneObject = {}

zoneObject.onInstanceZoneIn = function(player, instance)
    player:entityVisualPacket('ins1')
end

zoneObject.onZoneIn = function(player, prevZone)
    player:entityVisualPacket('zin1')

    return -1
end

zoneObject.afterZoneIn = function(player)
    player:entityVisualPacket('aft1')
end

return zoneObject

-----------------------------------
-- Area: Ranguemont Pass
--  NPC: Myffore
-- !pos -179.951 4 -172.234 166
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    player:startEvent(1)
end

entity.onEventFinish = function(player, csid, option, npc)
    if csid == 1 and option == 0 then
        local DoorID = npc:getID() + 1
        GetNPCByID(DoorID):openDoor(10)

        -- Retail shows fust and fued on the Stone Plat to everyone near it when this event ends
        -- with option 0, and fust again about 12 s later (tools/mogsafe/changes/event_visuals_1217).
        local platID = npc:getID() + 3
        SendEntityVisualPacket(platID, 'fust')
        SendEntityVisualPacket(platID, 'fued')
        npc:timer(12000, function(npcArg)
            SendEntityVisualPacket(platID, 'fust')
        end)
    end
end

return entity

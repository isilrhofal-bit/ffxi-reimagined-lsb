-----------------------------------
-- Area: Grand Palace of Hu'Xzoi
--  NPC: _iy9 (Cermet Portal)
-- !pos 420 -1.85 480 34
-----------------------------------
---@type TNpcEntity
local entity = {}

-- Retail, when a character talks to the portal: crki on the portal at once, the portal opens 2 s
-- later, closes 10 s after that, and cryq on the portal as it closes, seen by everyone near it.
-- It opens so during A Fate Decided and after it (tools/mogsafe/changes/door_visuals_1217).
entity.onTrigger = function(player, npc)
    if
        npc:getAnimation() ~= xi.animation.CLOSE_DOOR or
        npc:getLocalVar('opening') == 1
    then
        return
    end

    npc:setLocalVar('opening', 1)
    SendEntityVisualPacket(npc:getID(), 'crki')
    npc:timer(2000, function(npcArg)
        npcArg:setAnimation(xi.animation.OPEN_DOOR)
        npcArg:timer(10000, function(portal)
            portal:setAnimation(xi.animation.CLOSE_DOOR)
            SendEntityVisualPacket(portal:getID(), 'cryq')
            portal:setLocalVar('opening', 0)
        end)
    end)
end

return entity

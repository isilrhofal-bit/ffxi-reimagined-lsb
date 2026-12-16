-----------------------------------
-- Area: Mog Garden
--  NPC: Mog Dinghy
-- !zone 280
-----------------------------------
-- Two NPCs use this script: the dock in the garden (event 1015) and the rearing grounds
-- (event 1089). Capture 2026-12-10: 1089 started with the parameters below, and option 2 put
-- the character in Western Adoulin at xi.mog_garden.WESTERN_ADOULIN_DOCK. The 1089 parameters
-- are copied as sent; their meaning is not known.
-----------------------------------
local ID = zones[xi.zone.MOG_GARDEN]
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    if npc:getID() == ID.npc.MOG_DINGHY_REARING then
        player:startEvent(xi.mog_garden.event.DINGHY_REARING, 5, 0x636346, 0x2700FF, 1768, 1, 0, 0x646464, 0)
        return
    end

    -- TODO: Cap and figure this out
    player:startEvent(xi.mog_garden.event.DINGHY_DOCK, 1, 1, 1, 1, 1, 1, 1, 1)
end

entity.onEventFinish = function(player, csid, option, npc)
    if
        csid ~= xi.mog_garden.event.DINGHY_DOCK and
        csid ~= xi.mog_garden.event.DINGHY_REARING
    then
        return
    end

    -- Option 2 of 1089 and option 3 of 1015 are from captures; the other options follow the
    -- existing script's reading (1: whence I came, 2: Western Adoulin, 3: Eastern Adoulin).
    if option == 1 then
        -- Whence I came: back into the own Mog House the garden was entered from. The garden is
        -- entered only from a Mog House, and zoning sets the previous zone on every zone-out.
        if not player:returnToOwnMogHouse(player:getPreviousZone()) then
            player:warp()
        end
    elseif option == 2 then
        local dock = xi.mog_garden.WESTERN_ADOULIN_DOCK
        player:setPos(dock.x, dock.y, dock.z, dock.rot, xi.zone.WESTERN_ADOULIN)
    elseif option == 3 then
        -- Mogsafe captures WA0jIsIB7V3H (packets 3262 and 9888) and szpNtVsMOnhY (packet 10292) answer
        -- 1015 with option 3; the next 0x00A puts the character in Eastern Adoulin at this position.
        local dock = xi.mog_garden.EASTERN_ADOULIN_DOCK
        player:setPos(dock.x, dock.y, dock.z, dock.rot, xi.zone.EASTERN_ADOULIN)
    end
end

return entity

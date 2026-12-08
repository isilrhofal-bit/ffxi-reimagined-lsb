-----------------------------------
-- Area: Eastern Adoulin (257)
--  NPC: Bernegeois
-- !pos -70.618 -0.150 -5.839 257
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    local stock =
    {
        { xi.item.BOTTLE_OF_FRONTIER_SODA,    125 },
        { xi.item.BAR_OF_CAMPFIRE_CHOCOLATE,   20 },
        { xi.item.TRAIL_COOKIE,                 8 },
        { xi.item.PIECE_OF_CASCADE_CANDY,      20 },
        { xi.item.SLICE_OF_GRILLED_HARE,      184 },
        { xi.item.BOWL_OF_MUSHROOM_SOUP,     7000 },
        { xi.item.CUP_OF_CHOCOMILK,          4560 },
        { xi.item.POT_OF_SAN_DORIAN_TEA,     2772 },
    }

    xi.shop.general(player, stock)
end

return entity

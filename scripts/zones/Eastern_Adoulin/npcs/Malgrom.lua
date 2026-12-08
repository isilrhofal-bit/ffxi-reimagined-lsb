-----------------------------------
-- Area: Eastern Adoulin (257)
--  NPC: Malgrom
-- !pos -131.978 0.000 -5.342 257
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    local stock =
    {
        { xi.item.SENROH_SKEWER,   6832 },
        { xi.item.ROAST_CARP,       520 },
        { xi.item.NEBIMONITE_BAKE, 1800 },
        { xi.item.ROAST_TROUT,      600 },
    }

    xi.shop.general(player, stock)
end

return entity

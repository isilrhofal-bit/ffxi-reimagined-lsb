-----------------------------------
-- Area: Port Bastok
--  NPC: Numa
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    local stock =
    {
        { xi.item.HACHIMAKI,                 825, 2 },
        { xi.item.COTTON_HACHIMAKI,         4884, 1 },
        { xi.item.KENPOGI,                  1245, 2 },
        { xi.item.COTTON_DOGI,              7360, 1 },
        { xi.item.TEKKO,                     685, 2 },
        { xi.item.COTTON_TEKKO,             4050, 1 },
        { xi.item.SITABAKI,                 995, 2 },
        { xi.item.COTTON_SITABAKI,          5898, 1 },
        { xi.item.KYAHAN,                    635, 2 },
        { xi.item.COTTON_KYAHAN,            3774, 1 },
        { xi.item.SILVER_OBI,               3678, 1 },
        { xi.item.BAMBOO_STICK,              144, 2 },
        { xi.item.TOOLBAG_INOSHISHINOFUDA, 15000, 3 },
        { xi.item.TOOLBAG_SHIKANOFUDA,     20000, 3 },
        { xi.item.TOOLBAG_CHONOFUDA,       20000, 3 },
        { xi.item.PICKAXE,                   200, 3 },
    }

    player:showText(npc, zones[xi.zone.PORT_BASTOK].text.NUMA_SHOP_DIALOG)
    xi.shop.nation(player, stock, xi.nation.BASTOK)
end

return entity

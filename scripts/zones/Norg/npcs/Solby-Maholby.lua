-----------------------------------
-- Area: Norg
--  NPC: Solby-Maholby
-----------------------------------
---@type TNpcEntity
local entity = {}

entity.onTrigger = function(player, npc)
    local stock =
    {
        { xi.item.LUGWORM,                     12 },
        { xi.item.EARTH_SPIRIT_PACT,          500 },
        { xi.item.NORG_WAYSTONE,            10000 },
        { xi.item.SCROLL_OF_AISHA_ICHI,     88200 },
        { xi.item.SCROLL_OF_MYOSHU_ICHI,    94185 },
        { xi.item.SCROLL_OF_YURIN_ICHI,     91195 },
        { xi.item.SCROLL_OF_MIGAWARI_ICHI, 147840 },
        { xi.item.SCROLL_OF_GEKKA_ICHI,    155910 },
        { xi.item.SCROLL_OF_YAIN_ICHI,     155910 },
        { xi.item.SCROLL_OF_KATON_SAN,     119250 },
        { xi.item.SCROLL_OF_HYOTON_SAN,    119250 },
        { xi.item.SCROLL_OF_HUTON_SAN,     119250 },
        { xi.item.SCROLL_OF_DOTON_SAN,     119250 },
        { xi.item.SCROLL_OF_RAITON_SAN,    119250 },
        { xi.item.SCROLL_OF_SUITON_SAN,    119250 },
    }

    player:showText(npc, zones[xi.zone.NORG].text.SOLBYMAHOLBY_SHOP_DIALOG, 0, 0, 0, 0, true, false)
    xi.shop.general(player, stock, xi.fameArea.NORG)
end

return entity

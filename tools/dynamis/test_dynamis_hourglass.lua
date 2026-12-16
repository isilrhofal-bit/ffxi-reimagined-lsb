-----------------------------------
-- Dynamis hourglass NPC tests (Haggleblix, Antiqix, Lootblox), without the map server or the database.
--
-- Run from the repository root:
--   luajit tools/dynamis/test_dynamis_hourglass.lua
--
-- Loads the real scripts/globals/dynamis.lua, scripts/globals/npc_util.lua and the three zones'
-- IDs.lua, with stand-ins only for the player and the trade (the core binding), and checks that
-- each trade starts the event that onEventFinish then pays out for: the Timeless Hourglass refund
-- and the Prismatic Hourglass purchase. The payout is checked at the player calls the core makes
-- (addGil, addKeyItem, messageSpecial with the zone's message id), not at npcUtil. Retail event ids are from Mogsafe captures: a 50,000 gil
-- trade starts event 152 at Lootblox (https://lens.sruon.dev/c/xtmOS7uWSOQ8#packet=3443) and 96 at
-- Antiqix (https://lens.sruon.dev/c/pyoXkQeHSgiW#packet=19357), each with key item 1550 as its first
-- parameter; no capture holds a refund.
-----------------------------------

-- Enum tables from data/enums/*.yaml, names upper-cased as the generated Lua tables have them.
local function loadYamlEnum(path)
    local values = {}
    local file   = assert(io.open(path))
    for line in file:lines() do
        local name, value = line:match('^  ([%w_]+):%s+(%-?%d+)')
        if name then
            values[string.upper(name)] = tonumber(value)
        end
    end

    file:close()
    return values
end

-- Any other enum the file reads at load time gets a distinct number per name.
local nextAuto = 100000
xi = setmetatable({}, {
    __index = function(t, key)
        local value = setmetatable({}, {
            __index = function(enum, name)
                nextAuto = nextAuto + 1
                rawset(enum, name, nextAuto)
                return nextAuto
            end,
        })
        rawset(t, key, value)
        return value
    end,
})

dofile('scripts/enum/item.lua')
xi.zone    = loadYamlEnum('data/enums/zone.yaml')
xi.keyItem = loadYamlEnum('data/enums/key_item.yaml')
xi.settings =
{
    main =
    {
        TIMELESS_HOURGLASS_COST    = 500000,
        PRISMATIC_HOURGLASS_COST   = 50000,
        CURRENCY_EXCHANGE_RATE     = 100,
        ENABLE_EXCHANGE_100S_TO_1S = false,
    },
}

xi.settings.main.GIL_RATE = 1.000

-- The zones' IDs.lua look up entity ids from the map server at load; the message ids are literals.
function GetFirstID()
    return 0
end

function GetTableOfIDs()
    return {}
end

zones = {}
local zoneIds =
{
    [xi.zone.BEADEAUX]       = dofile('scripts/zones/Beadeaux/IDs.lua'),
    [xi.zone.CASTLE_OZTROJA] = dofile('scripts/zones/Castle_Oztroja/IDs.lua'),
    [xi.zone.DAVOI]          = dofile('scripts/zones/Davoi/IDs.lua'),
}

dofile('scripts/globals/npc_util.lua')

local realRequire = require
require = function(name)
    if string.find(name, '^scripts/') then
        return true
    end

    return realRequire(name)
end

dofile('scripts/globals/dynamis.lua')
require = realRequire

-----------------------------------
-- Stand-ins for the player and the trade
-----------------------------------
local function makePlayer(zoneId)
    local player = { zoneId = zoneId, events = {}, tradeCompleted = 0, keyItems = {}, calls = {} }

    function player:getZoneID()
        return self.zoneId
    end

    function player:hasKeyItem(keyItem)
        return self.keyItems[keyItem] == true
    end

    function player:setLocalVar()
    end

    function player:startEvent(csid, ...)
        table.insert(self.events, { csid = csid, params = { ... } })
    end

    function player:tradeComplete()
        self.tradeCompleted = self.tradeCompleted + 1
    end

    function player:addGil(amount)
        table.insert(self.calls, { 'addGil', amount })
    end

    function player:addKeyItem(keyItem)
        self.keyItems[keyItem] = true
        table.insert(self.calls, { 'addKeyItem', keyItem })
    end

    function player:messageSpecial(messageId, ...)
        table.insert(self.calls, { 'messageSpecial', messageId, ... })
    end

    function player:getZoneName()
        return tostring(self.zoneId)
    end

    return player
end

local function makeTrade(itemId, gil)
    local trade = {}

    function trade:getGil()
        return gil or 0
    end

    function trade:getItemCount()
        return 1
    end

    function trade:getItemId(slot)
        return slot == 0 and itemId or nil
    end

    function trade:hasItemQty(id, qty)
        return itemId ~= nil and id == itemId and qty == 1
    end

    return trade
end

-----------------------------------
-- Test runner
-----------------------------------
local passed = 0
local failed = 0

local function same(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then
        return a == b
    end

    if #a ~= #b then
        return false
    end

    for i = 1, #a do
        if not same(a[i], b[i]) then
            return false
        end
    end

    return true
end

local function show(value)
    if type(value) ~= 'table' then
        return tostring(value)
    end

    local parts = {}
    for i = 1, #value do
        parts[i] = show(value[i])
    end

    return string.format('[%s]', table.concat(parts, ', '))
end

local function check(name, actual, expected)
    if same(actual, expected) then
        passed = passed + 1
    else
        failed = failed + 1
        print(string.format('FAIL %s: got %s, expected %s', name, show(actual), show(expected)))
    end
end

-----------------------------------
-- Each NPC: the event a trade starts is the one its finish handler pays out for
-----------------------------------
local npcs =
{
    { name = 'Haggleblix', zone = xi.zone.BEADEAUX,       prismaticCs = 152, refundCs = 153 },
    { name = 'Antiqix',    zone = xi.zone.CASTLE_OZTROJA, prismaticCs = 96,  refundCs = 97  },
    { name = 'Lootblox',   zone = xi.zone.DAVOI,          prismaticCs = 152, refundCs = 153 },
}

check('zone ids', { xi.zone.BEADEAUX, xi.zone.CASTLE_OZTROJA, xi.zone.DAVOI }, { 147, 151, 149 })
check('key item ids', { xi.keyItem.PRISMATIC_HOURGLASS, xi.keyItem.VIAL_OF_SHROUDED_SAND }, { 1550, 492 })
check('message ids', {
    zoneIds[xi.zone.BEADEAUX].text.GIL_OBTAINED, zoneIds[xi.zone.BEADEAUX].text.KEYITEM_OBTAINED,
    zoneIds[xi.zone.CASTLE_OZTROJA].text.GIL_OBTAINED, zoneIds[xi.zone.CASTLE_OZTROJA].text.KEYITEM_OBTAINED,
    zoneIds[xi.zone.DAVOI].text.GIL_OBTAINED, zoneIds[xi.zone.DAVOI].text.KEYITEM_OBTAINED,
}, { 6396, 6398, 6581, 6583, 6396, 6398 })

for _, entry in ipairs(npcs) do
    -- Timeless Hourglass refund
    do
        local player = makePlayer(entry.zone)
        player.keyItems[xi.keyItem.VIAL_OF_SHROUDED_SAND] = true
        xi.dynamis.hourglassAndCurrencyExchangeNPCOnTrade(player, nil, makeTrade(xi.item.TIMELESS_HOURGLASS))
        check(string.format('%s refund starts one event', entry.name), #player.events, 1)
        local csid = player.events[1] and player.events[1].csid
        check(string.format('%s refund event', entry.name), csid, entry.refundCs)

        xi.dynamis.hourglassAndCurrencyExchangeNPCOnEventFinish(player, csid, 0, nil)
        check(string.format('%s refund takes the hourglass', entry.name), player.tradeCompleted, 1)
        local text = zoneIds[entry.zone].text
        check(string.format('%s refund pays 500000 gil', entry.name), player.calls,
            { { 'addGil', 500000 }, { 'messageSpecial', text.GIL_OBTAINED, 500000 } })
    end

    -- Prismatic Hourglass purchase
    do
        local player = makePlayer(entry.zone)
        player.keyItems[xi.keyItem.VIAL_OF_SHROUDED_SAND] = true
        xi.dynamis.hourglassAndCurrencyExchangeNPCOnTrade(player, nil, makeTrade(nil, 50000))
        local event = player.events[1] or {}
        check(string.format('%s prismatic event', entry.name), event.csid, entry.prismaticCs)
        check(string.format('%s prismatic event parameters', entry.name), event.params, { 1550 })

        xi.dynamis.hourglassAndCurrencyExchangeNPCOnEventFinish(player, event.csid, 0, nil)
        check(string.format('%s prismatic takes the gil', entry.name), player.tradeCompleted, 1)
        local text = zoneIds[entry.zone].text
        check(string.format('%s prismatic gives the key item', entry.name), player.calls,
            { { 'addKeyItem', 1550 }, { 'messageSpecial', text.KEYITEM_OBTAINED, 1550 } })
    end
end

print(string.format('%d passed, %d failed', passed, failed))
os.exit(failed == 0 and 0 or 1)

-----------------------------------
-- Mog Garden script tests, without the map server or the database.
--
-- Run from the repository root:
--   luajit tools/mog_garden/test_mog_garden.lua
--
-- Loads the real scripts/zones/Mog_Garden/IDs.lua, scripts/globals/mog_garden.lua,
-- scripts/globals/mog_garden_data.lua and the NPC scripts with stand-ins for the core
-- functions, and checks the event parameters against the retail capture of 2026-12-10
-- (retail-ref/pktlog-2026-12-10/pktlog_20261210_201213.log in ffxi-reimagined).
-----------------------------------

local mogGardenZone   = 280
local firstId     = 0x1118000
local startTime          = 1800000000
local nextMidnight = 1800050000

local clock = { now = startTime, midnight = nextMidnight }

-----------------------------------
-- Core stand-ins
-----------------------------------
xi = {}
xi.zone   =
{
    MOG_GARDEN         = mogGardenZone,
    WESTERN_ADOULIN    = 256,
    EASTERN_ADOULIN    = 257,
    SOUTHERN_SAN_DORIA = 230,
    BASTOK_MINES       = 234,
    WINDURST_WATERS    = 238,
}
xi.status = { NORMAL = 0, DISAPPEAR = 2 }
xi.nation = { SANDORIA = 0, BASTOK = 1, WINDURST = 2 }

-- Zones whose own Mog House player:returnToOwnMogHouse accepts (zoneutils::HasMogHouse: the
-- zmr* and zms* entrances), as far as these tests use them.
local mogHouseZones = { [230] = true, [232] = true, [234] = true, [236] = true, [238] = true, [239] = true, [240] = true, [241] = true, [245] = true, [246] = true, [256] = true, [257] = true }

-- Script name to first NPC id, read from data/zones/mog_garden/npcs.yaml.
local firstIds = {}
local npcScripts = {}
do
    local file = assert(io.open('data/zones/mog_garden/npcs.yaml'))
    local id
    for line in file:lines() do
        local found = line:match('^  (%d+):')
        if found then
            id = tonumber(found)
        end

        local script = line:match('^    script:%s+(%S+)')
        if script and id then
            npcScripts[id] = script
            if not firstIds[script] or id < firstIds[script] then
                firstIds[script] = id
            end
        end
    end

    file:close()
end

function GetFirstID(name)
    return assert(firstIds[name], string.format('no NPC with script %s', name))
end

function GetSystemTime()
    return clock.now
end

function JstMidnight()
    return clock.midnight
end

math.randomInt = function(low, high)
    return math.random(low, high)
end

local npcs = {}
local function makeNpc(id)
    local npc = { id = id, status = 0 }
    function npc:getID()
        return self.id
    end

    function npc:setStatus(status)
        self.status = status
    end

    return npc
end

for id in pairs(npcScripts) do
    npcs[id] = makeNpc(id)
end

function GetNPCByID(id)
    return npcs[id]
end

local function makePlayer()
    local player =
    {
        charVars  = {},
        localVars = {},
        gil       = 1000,
        freeSlots = 30,
        items     = {},
        events    = {},
        updates   = {},
        messages  = {},
        traded    = false,
        x         = 0,
        y         = 0,
        z         = 0,
        rot       = 0,
        zoneId    = mogGardenZone,
        prevZone  = 0,
        nation    = 0,
        served    = true,
        returns   = {},
    }

    function player:getRotPos()
        return self.rot
    end

    function player:getZoneID()
        return self.zoneId
    end

    function player:getNation()
        return self.nation
    end

    function player:getName()
        return 'Tester'
    end

    function player:getXPos()
        return self.x
    end

    function player:getYPos()
        return self.y
    end

    function player:getZPos()
        return self.z
    end

    function player:getPreviousZone()
        return self.prevZone
    end

    -- As the core: true and sent home only for a zone with a Mog House that a process serves.
    function player:returnToOwnMogHouse(zoneId)
        table.insert(self.returns, zoneId)
        if mogHouseZones[zoneId] and self.served then
            self.returnedTo = zoneId
            return true
        end

        return false
    end

    function player:warp()
        self.warped = true
    end

    function player:getCharVar(name)
        return self.charVars[name] or 0
    end

    function player:setCharVar(name, value)
        self.charVars[name] = value
    end

    function player:getLocalVar(name)
        return self.localVars[name] or 0
    end

    function player:setLocalVar(name, value)
        self.localVars[name] = value
    end

    function player:startEvent(id, ...)
        table.insert(self.events, { id = id, params = { ... } })
    end

    function player:updateEvent(...)
        table.insert(self.updates, { ... })
    end

    function player:messageSpecial(textId, ...)
        table.insert(self.messages, { text = textId, params = { ... } })
    end

    function player:getFreeSlotsCount()
        return self.freeSlots
    end

    function player:addItem(itemId)
        table.insert(self.items, itemId)
        self.freeSlots = self.freeSlots - 1
        return true
    end

    function player:getGil()
        return self.gil
    end

    function player:addGil(amount)
        self.gil = self.gil + amount
    end

    function player:delGil(amount)
        self.gil = self.gil - amount
    end

    function player:confirmTrade()
        self.traded = true
    end

    function player:setPos(x, y, z, rot, zone)
        self.pos = { x = x, y = y, z = z, rot = rot, zone = zone }
    end

    return player
end

local function makeTrade(itemId)
    return
    {
        getItemCount = function()
            return 1
        end,

        getItemId = function(_, slot)
            return slot == 0 and itemId or 0
        end,
    }
end

-----------------------------------
-- Load the scripts under test
-----------------------------------
dofile('scripts/zones/Mog_Garden/IDs.lua')
dofile('scripts/globals/mog_garden.lua')
dofile('scripts/globals/mog_garden_data.lua')

local ID   = zones[mogGardenZone]
local data = xi.mog_garden.data

local scripts = {}
local function scriptOf(index)
    local name = npcScripts[firstId + index]
    if not scripts[name] then
        scripts[name] = dofile(string.format('scripts/zones/Mog_Garden/npcs/%s.lua', name))
    end

    return scripts[name], npcs[firstId + index]
end

local zone = dofile('scripts/zones/Mog_Garden/Zone.lua')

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

local function inList(list, itemId)
    for _, entry in ipairs(list) do
        if entry[1] == itemId then
            return true
        end
    end

    return false
end

-----------------------------------
-- IDs.lua
-----------------------------------
check('MOG_DINGHY is index 0x1E', ID.npc.MOG_DINGHY, firstId + 0x1E)
check('MOG_DINGHY_REARING is index 0x1F', ID.npc.MOG_DINGHY_REARING, firstId + 0x1F)
check('GARDEN_FURROW is index 0x20', ID.npc.GARDEN_FURROW, firstId + 0x20)
check('MINERAL_VEIN is index 0x2B', ID.npc.MINERAL_VEIN, firstId + 0x2B)
check('GARDEN_STRONGBOX is index 0x72', ID.npc.GARDEN_STRONGBOX, firstId + 0x72)
check('MANDRAGORA_ASSISTANT is index 0x90', ID.npc.MANDRAGORA_ASSISTANT, firstId + 0x90)

-- Every point in the data has an NPC with a script file.
for index in pairs(data.points) do
    local script = scriptOf(index)
    check(string.format('script for index 0x%X', index), type(script), 'table')
end

-----------------------------------
-- Zone: visibility, zone-in event, rearing grounds path
-----------------------------------
do
    local trigger
    local zoneObject =
    {
        getNPCs = function()
            local list = {}
            for _, npc in pairs(npcs) do
                table.insert(list, npc)
            end

            return list
        end,

        registerCuboidTriggerArea = function(_, id, x1, y1, z1, x2, y2, z2)
            trigger = { id = id, x1 = x1, y1 = y1, z1 = z1, x2 = x2, y2 = y2, z2 = z2 }
        end,
    }

    zone.onInitialize(zoneObject)

    for _, index in ipairs(data.visibleIndices) do
        check(string.format('index 0x%X shown', index), npcs[firstId + index].status, xi.status.NORMAL)
    end

    check('Plant00 (0x37) hidden', npcs[firstId + 0x37].status, xi.status.DISAPPEAR)
    check('Green Thumb Moogle shown', npcs[ID.npc.GREEN_THUMB_MOOGLE].status, xi.status.NORMAL)

    local function inside(x, y, z)
        return x >= trigger.x1 and x <= trigger.x2 and y >= trigger.y1 and y <= trigger.y2 and z >= trigger.z1 and z <= trigger.z2
    end

    -- Capture: the event started at x -31.2, y 0.69, z -13.42 and not yet at x -30.27.
    check('trigger contains -31.2, 0.69, -13.42', inside(-31.2, 0.69, -13.42), true)
    check('trigger excludes -30.27, 0.71, -13.37', inside(-30.27, 0.71, -13.37), false)
    check('trigger excludes the arrival point', inside(2.517, 0.452, -5.068), false)

    local player = makePlayer()
    check('onZoneIn returns event 1000', zone.onZoneIn(player, 0), 1000)
    check('arrival position', { player.pos.x, player.pos.y, player.pos.z, player.pos.rot }, { 2.517, 0.452, -5.068, 207 })

    -- Capture: event 1000, option 1 and option 11 at rank 7 with no furrow planted.
    zone.onEventUpdate(player, 1000, 1, nil)
    check('1000 option 1', player.updates[1], { 0x80777777, 0xFC, 0x2000013, 0, 0, 0, 0x11, 0 })
    zone.onEventUpdate(player, 1000, 11, nil)
    check('1000 option 11 (no crops)', player.updates[2], { 0, 0, 0, 0, 0, 0, 0x6464, 0 })

    local area = {}
    function area:getTriggerAreaID()
        return 1
    end

    zone.onTriggerAreaEnter(player, area)
    check('trigger starts 1086 without parameters', player.events[1], { id = 1086, params = {} })

    -- Capture: option 72 (0x05C with the new position) answered with [0, 1, 0, ...].
    check('1086 option 72 returns 1', zone.onEventUpdate(player, 1086, 72, nil), 1)
    check('1086 option 72 update', player.updates[3], { 0, 1, 0, 0, 0, 0, 0, 0 })
    zone.onEventUpdate(player, 1086, 1, nil)
    check('1086 option 1', player.updates[4], { 0x777777, 0xEC, 0x2000013, 0, 0, 0, 0, 0 })
end

-----------------------------------
-- Mineral Vein #1 at index 0x2C: event 1042
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x2C)
    script.onTrigger(player, npc)
    check('vein start', player.events[1].id, 1042)
    check('vein start params', { player.events[1].params[1], player.events[1].params[2], player.events[1].params[3] }, { 7, 0, 14 })

    script.onEventUpdate(player, 1042, 1, npc)
    check('vein update', player.updates[1], { 0, 0, 0, 13, 0, 0, 0, 0 })
    check('vein gives 2 items', #player.items, 2)
    check('vein item 1 from the 1042 list', inList(data.items[1042], player.items[1]), true)
    check('vein messages are 6395', { player.messages[1].text, player.messages[2].text }, { 6395, 6395 })

    -- Charges run out after 14 harvests at rank 7, and nothing more is given.
    for _ = 2, 14 do
        script.onEventUpdate(player, 1042, 1, npc)
    end

    check('vein after 14 harvests', player.updates[14][4], 0)
    script.onEventUpdate(player, 1042, 1, npc)
    check('vein exhausted gives nothing', #player.items, 28)

    -- The next JST day refills the charges.
    clock.midnight = nextMidnight + 86400
    script.onTrigger(player, npc)
    check('vein refilled next day', player.events[2].params[3], 14)
    clock.midnight = nextMidnight

    -- The cancel option gives nothing.
    local before = #player.items
    script.onEventUpdate(player, 1042, 0x40000000, npc)
    check('vein cancel gives nothing', #player.items, before)
end

-----------------------------------
-- Arboreal Grove #3 at index 0x28: event 1022, option 0 harvests
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x28)
    script.onTrigger(player, npc)
    check('grove start', { player.events[1].id, player.events[1].params[1], player.events[1].params[3] }, { 1022, 7, 14 })
    script.onEventUpdate(player, 1022, 0, npc)
    check('grove update', player.updates[1], { 0, 0, 0, 13, 0, 0, 0, 0 })
    check('grove gives 2 items', #player.items, 2)

    -- Rank 1: 3 charges, 1 item per harvest.
    local low = makePlayer()
    low.charVars['[MogGarden]Rank'] = 1
    script.onTrigger(low, npc)
    check('grove rank 1 charges', low.events[1].params[3], 3)
    script.onEventUpdate(low, 1022, 0, npc)
    check('grove rank 1 gives 1 item', #low.items, 1)
end

-----------------------------------
-- Garden Furrow #2 at index 0x21: plant 1007, harvest 1013
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x21)

    script.onTrigger(player, npc)
    check('empty furrow', player.events[1], { id = 1013, params = { 0x640007, 0, 0, 0, 0, 0, 0, 1 } })

    script.onTrade(player, npc, makeTrade(572))
    check('seed taken at the trade', player.traded, true)
    check('plant event', player.events[2].id, 1007)
    check('plant params', player.events[2].params, { 572, 0, 0, 0, 3, 0xC0000000, 0, 100 })

    script.onEventFinish(player, 1007, 16, npc)
    check('seed stored', player.charVars['[MogGarden]FurrowSeed2'], 572)

    -- A second seed is refused while the furrow is planted.
    local tradedBefore = #player.events
    player.traded = false
    script.onTrade(player, npc, makeTrade(573))
    check('second seed refused', { player.traded, #player.events }, { false, tradedBefore })

    -- Not ripe yet: harvest option gives nothing.
    script.onTrigger(player, npc)
    check('growing furrow params', { player.events[3].params[2], player.events[3].params[5], player.events[3].params[7] }, { 572, 0, 0 })
    script.onEventUpdate(player, 1013, 18, npc)
    check('unripe harvest gives nothing', #player.items, 0)

    -- After the next JST midnight, 3 crops at rank 7.
    clock.now = nextMidnight + 3600
    script.onTrigger(player, npc)
    local ripe = player.events[4].params
    check('ripe furrow params', { ripe[1], ripe[2], ripe[3], ripe[4], ripe[5], ripe[7], ripe[8] }, { 0x640007, 572, 0, 0, 1, 600, 4 })
    check('ripe furrow state', ripe[6], 0xC0000000 + math.floor((nextMidnight + 3600 - startTime) / 60))

    local player2 = player
    zone.onEventUpdate(player2, 1000, 11, nil)
    check('1000 option 11 shows the ripe furrow', { player2.updates[#player2.updates][1], player2.updates[#player2.updates][5] }, { 0, 600 })

    script.onEventUpdate(player, 1013, 18, npc)
    check('harvest gives 3 crops', #player.items, 3)
    for i = 1, 3 do
        check(string.format('crop %d from the seed 572 list', i), inList(data.crops[572], player.items[i]), true)
    end

    check('harvest update', player.updates[#player.updates], { 0, 0, 0, 0, 0, 0, 0, 0 })
    script.onTrigger(player, npc)
    check('furrow empty after harvest', player.events[5].params, { 0x640007, 0, 0, 0, 0, 0, 0, 1 })
    clock.now = startTime

    -- A cancelled planting gives the seed back.
    local other = makePlayer()
    script.onTrade(other, npc, makeTrade(940))
    script.onEventFinish(other, 1007, 0x40000000, npc)
    check('cancelled planting returns the seed', other.items, { 940 })
    check('cancelled planting leaves the furrow empty', other:getCharVar('[MogGarden]FurrowSeed2'), 0)

    -- A disconnect during the planting event keeps the seed in a char variable; the next
    -- trigger gives it back once, and so does the next zone-in.
    for _, settle in ipairs({
        function(p)
            script.onTrigger(p, npc)
        end,
        function(p)
            zone.onZoneIn(p, 0)
        end,
    }) do
        local lost = makePlayer()
        script.onTrade(lost, npc, makeTrade(940))
        check('the pending seed is kept past the session', lost.charVars['[MogGarden]FurrowPending2'], 940)
        lost.localVars = {}
        settle(lost)
        check('the pending seed comes back', lost.items, { 940 })
        check('and is cleared', lost:getCharVar('[MogGarden]FurrowPending2'), 0)
        settle(lost)
        check('only once', lost.items, { 940 })
    end

    -- With no free slot the pending seed waits for the next try.
    local full = makePlayer()
    script.onTrade(full, npc, makeTrade(940))
    full.freeSlots = 0
    script.onTrigger(full, npc)
    check('a full bag keeps the pending seed', full:getCharVar('[MogGarden]FurrowPending2'), 940)

    -- An item that is not a seed is not taken.
    local wrong = makePlayer()
    script.onTrade(wrong, npc, makeTrade(4096))
    check('non-seed not taken', { wrong.traded, #wrong.events }, { false, 0 })
end

-----------------------------------
-- Pond Dredger at index 0x33: event 1003, the catch at the finish
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x33)
    script.onTrigger(player, npc)
    check('pond start', { player.events[1].id, player.events[1].params[1] }, { 1003, 7 })
    script.onEventFinish(player, 1003, 0, npc)
    check('pond gives 8 items at rank 7', #player.items, 8)
    check('pond 8 messages 6395', #player.messages, 8)

    script.onTrigger(player, npc)
    script.onEventFinish(player, 1003, 0, npc)
    check('pond once per day', #player.items, 8)
end

-----------------------------------
-- Flotsam at index 0x36: event 1065 without parameters; two updates give one item
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x36)
    script.onTrigger(player, npc)
    check('flotsam start', player.events[1], { id = 1065, params = {} })
    script.onEventUpdate(player, 1065, 1, npc)
    script.onEventUpdate(player, 1065, 1, npc)
    check('flotsam gives one item', #player.items, 1)
    script.onTrigger(player, npc)
    check('flotsam done today: no event', #player.events, 1)
    check('flotsam done today: message 6409', player.messages[#player.messages].text, 6409)
end

-----------------------------------
-- Garden Strongbox at index 0x72: event 1073
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x72)
    script.onTrigger(player, npc)
    check('strongbox start (empty)', player.events[1], { id = 1073, params = { 0, 0, 0, 0, 0, 0, 0, 0 } })

    -- Capture: option 0x80000001 puts 1 gil in.
    script.onEventUpdate(player, 1073, 0x80000001, npc)
    check('deposit update', player.updates[1], { 1, 1, 0, 0, 0, 0, 0, 0 })
    check('deposit takes 1 gil', player.gil, 999)

    script.onTrigger(player, npc)
    check('strongbox start (1 gil)', player.events[2].params[1], 1)

    -- Capture: option 1 takes 1 gil out, message 6397.
    script.onEventUpdate(player, 1073, 1, npc)
    check('withdraw update', player.updates[2], { 2, 1, 0, 0, 0, 0, 0, 0 })
    check('withdraw message', player.messages[1], { text = 6397, params = { 1 } })
    check('withdraw gives 1 gil', player.gil, 1000)

    script.onEventUpdate(player, 1073, 5, npc)
    check('withdraw more than stored refused', { player.updates[3], player.gil }, { { 0, 0, 0, 0, 0, 0, 0, 0 }, 1000 })

    script.onEventUpdate(player, 1073, 0x80000000 + 5000, npc)
    check('deposit more than carried refused', { player.updates[4], player.gil }, { { 0, 0, 0, 0, 0, 0, 0, 0 }, 1000 })
end

-----------------------------------
-- Mandragora Assistant at index 0x90: event 2077
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x90)
    script.onTrigger(player, npc)
    check('mandragora start', player.events[1], { id = 2077, params = { 0xF8000DA0, 0, 4, 0, 0, 1000, 3, 0 } })
    script.onEventUpdate(player, 2077, 9, npc)
    check('mandragora option 9', player.updates[1], { 0xF8000DA0, 2, 0, 0, 0, 1000, 0, 0 })
end

-----------------------------------
-- Mog Dinghy at the rearing grounds (index 0x1F): event 1089, option 2 to Western Adoulin
-----------------------------------
do
    local player = makePlayer()
    local script, npc = scriptOf(0x1F)
    script.onTrigger(player, npc)
    check('rearing dinghy start', player.events[1], { id = 1089, params = { 5, 0x636346, 0x2700FF, 1768, 1, 0, 0x646464, 0 } })
    script.onEventFinish(player, 1089, 2, npc)
    check('option 2 to Western Adoulin', { player.pos.x, player.pos.y, player.pos.z, player.pos.rot, player.pos.zone }, { 7.664, -0.750, -147.050, 163, 256 })

    local dock = makePlayer()
    local dockScript, dockNpc = scriptOf(0x1E)

    -- Option 3 to Eastern Adoulin: the 0x00A of Mogsafe captures WA0jIsIB7V3H (3275, 9900) and
    -- szpNtVsMOnhY (10306) after 1015, and L4N8tcvHTN-e (2206) after 1089.
    for _, csid in ipairs({ 1015, 1089 }) do
        local east = makePlayer()
        dockScript.onEventFinish(east, csid, 3, dockNpc)
        check(string.format('%d option 3 to Eastern Adoulin', csid), { east.pos.x, east.pos.y, east.pos.z, east.pos.rot, east.pos.zone }, { -56.006, -0.650, -136.429, 193, 257 })
    end

    -- Option 2 of 1015 to Western Adoulin: Mogsafe capture Zzc3jMqCLiBh (3213) lands at the
    -- 1089 dock (z -147.054 there; the 2026-12-10 log's -147.050 is kept, 4 mm apart).
    local west = makePlayer()
    dockScript.onEventFinish(west, 1015, 2, dockNpc)
    check('1015 option 2 to Western Adoulin', { west.pos.x, west.pos.y, west.pos.z, west.pos.rot, west.pos.zone }, { 7.664, -0.750, -147.050, 163, 256 })

    dockScript.onTrigger(dock, dockNpc)
    check('dock dinghy start', dock.events[1].id, 1015)
end

-----------------------------------
-- Whence I came: Mog Dinghy 1015 and 1089 option 1, Green Thumb Moogle 1016 option 0xFFB00FF.
-- Retail (tools/mogsafe/changes/mog_garden_whence_1219): back into the Mog House the garden was
-- entered from, or to the city position it was entered from; never the home point.
-----------------------------------
do
    local dockScript, dockNpc   = scriptOf(0x1E)
    local thumbScript, thumbNpc = scriptOf(ID.npc.GREEN_THUMB_MOOGLE - firstId)
    local whenceWays =
    {
        { name = 'dinghy 1015', script = dockScript,  npc = dockNpc,  csid = 1015, option = 1 },
        { name = 'dinghy 1089', script = dockScript,  npc = dockNpc,  csid = 1089, option = 1 },
        { name = 'moogle 1016', script = thumbScript, npc = thumbNpc, csid = 1016, option = 0xFFB00FF },
    }

    local function whence(way, player)
        way.script.onEventFinish(player, way.csid, way.option, way.npc)
    end

    -- The Mog House exit arrives at 0 0 0 with the house's zone as the previous zone.
    local function arriveFromMogHouse(player, zoneId)
        player.x, player.y, player.z = 0, 0, 0
        player.prevZone = zoneId
        zone.onZoneIn(player, zoneId)
        player.x, player.y, player.z = player.pos.x, player.pos.y, player.pos.z
        player.pos = nil
    end

    -- A login in the garden: the same char variables, the saved position, and the previous zone
    -- the map server has then (the garden itself after a logout there).
    local function relog(player)
        local again = makePlayer()
        again.charVars = player.charVars
        again.x, again.y, again.z = player.x, player.y, player.z
        again.prevZone = mogGardenZone
        again.nation   = player.nation
        zone.onZoneIn(again, mogGardenZone)
        return again
    end

    for _, way in ipairs(whenceWays) do
        -- Each city's Mog House: Windurst Woods, Port San d'Oria, Port Bastok, Port Jeuno,
        -- Western and Eastern Adoulin (the captures' entries).
        for _, home in ipairs({ 241, 232, 236, 246, 256, 257 }) do
            local player = makePlayer()
            arriveFromMogHouse(player, home)
            whence(way, player)
            check(string.format('%s: back into the Mog House of %d', way.name, home), { player.returnedTo, player.warped, player.pos }, { home, nil, nil })
        end

        -- Logout and login in the garden: the entry is kept.
        local player = makePlayer()
        arriveFromMogHouse(player, 241)
        local again = relog(player)
        whence(way, again)
        check(string.format('%s after a relog: the Mog House of 241', way.name), { again.returnedTo, again.warped }, { 241, nil })

        -- Entered from a city NPC event (SoA 1-5, Western Adoulin event 546): back to that spot.
        local walker = makePlayer()
        walker.zoneId = 256
        walker.x, walker.y, walker.z, walker.rot = 7.891, -0.150, -137.536, 161
        xi.mog_garden.enterFromCity(walker)
        check('city entry arrives at x -2.517', { walker.pos.x, walker.pos.y, walker.pos.z, walker.pos.rot, walker.pos.zone }, { -2.517, 0.452, -5.068, 207, mogGardenZone })
        walker.x, walker.y, walker.z, walker.pos = -2.517, 0.452, -5.068, nil
        walker.prevZone = 256
        zone.onZoneIn(walker, 256)
        whence(way, walker)
        check(string.format('%s: back to the city spot', way.name), { walker.pos.x, walker.pos.y, walker.pos.z, walker.pos.rot, walker.pos.zone, walker.returnedTo, walker.warped }, { 7.891, -0.15, -137.536, 161, 256, nil, nil })

        -- No record, still in the garden it entered from a Mog House before the record existed
        -- (no relog): the previous zone's Mog House. A San d'Oria character from Port Jeuno.
        local early = makePlayer()
        early.nation   = 0
        early.prevZone = 246
        whence(way, early)
        check(string.format('%s without a record, previous zone 246: Mog House of 246', way.name), { early.returnedTo, early.warped }, { 246, nil })

        -- No record (entered before it existed, then relogged): the nation's Mog House, never
        -- the home point.
        for nation, cityZone in pairs({ [0] = 230, [1] = 234, [2] = 238 }) do
            local old = makePlayer()
            old.nation   = nation
            old.prevZone = mogGardenZone
            whence(way, old)
            check(string.format('%s without a record, nation %d: Mog House of %d', way.name, nation, cityZone), { old.returnedTo, old.warped }, { cityZone, nil })
        end

        -- A recorded zone without a Mog House (a GM !zone from the field): the nation's.
        local field = makePlayer()
        field.nation = 1
        arriveFromMogHouse(field, 100)
        whence(way, field)
        check(string.format('%s from a zone without a Mog House: nation Mog House', way.name), { field.returns, field.returnedTo, field.warped }, { { 100, 234 }, 234, nil })

        -- Nothing served: the character stays, still not warped.
        local stuck = makePlayer()
        stuck.served = false
        arriveFromMogHouse(stuck, 241)
        whence(way, stuck)
        check(string.format('%s with nothing served: no warp, no move', way.name), { stuck.returnedTo, stuck.warped, stuck.pos }, { nil, nil, nil })
    end
end

-----------------------------------
-- SoA 1-5 Pioneer Registration: Western Adoulin event 546 option 1 enters the garden from the
-- city, and Whence I came then returns to that spot.
-----------------------------------
do
    local mission = {}
    local function missionEvent()
        return { replaceDefault = function(self)
            return self
        end }
    end

    Mission =
    {
        new = function(_, areaId, missionId)
            mission = { areaId = areaId, missionId = missionId, event = missionEvent }
            return mission
        end,
    }
    xi.mission = { log_id = { SOA = 12 }, id = { soa = { PIONEER_REGISTRATION = 6, LIFE_ON_THE_FRONTIER = 7 } } }
    xi.keyItem = xi.keyItem or {}

    local loaded = dofile('scripts/missions/soa/1_5_Pioneer_Registration.lua')
    local finish
    for _, section in ipairs(loaded.sections) do
        local western = section[xi.zone.WESTERN_ADOULIN]
        if western and western.onEventFinish and western.onEventFinish[546] then
            finish = western.onEventFinish[546]
        end
    end

    local pioneer = makePlayer()
    pioneer.zoneId = xi.zone.WESTERN_ADOULIN
    pioneer.x, pioneer.y, pioneer.z, pioneer.rot = 7.891, -0.150, -137.536, 161
    finish(pioneer, 546, 1, nil)
    check('SoA 1-5 546 option 1 arrives at the city arrival', { pioneer.pos.x, pioneer.pos.y, pioneer.pos.z, pioneer.pos.rot, pioneer.pos.zone }, { -2.517, 0.452, -5.068, 207, mogGardenZone })

    pioneer.x, pioneer.y, pioneer.z, pioneer.pos = -2.517, 0.452, -5.068, nil
    zone.onZoneIn(pioneer, xi.zone.WESTERN_ADOULIN)
    local dockScript, dockNpc = scriptOf(0x1E)
    dockScript.onEventFinish(pioneer, 1015, 1, dockNpc)
    check('SoA 1-5 entry: Whence I came to the Western Adoulin spot', { pioneer.pos.x, pioneer.pos.y, pioneer.pos.z, pioneer.pos.rot, pioneer.pos.zone, pioneer.returnedTo }, { 7.891, -0.15, -137.536, 161, 256, nil })

    local stays = makePlayer()
    finish(stays, 546, 0, nil)
    check('SoA 1-5 546 option 0 stays', stays.pos, nil)
end

-----------------------------------
-- Full inventory: 6387 and no item
-----------------------------------
do
    local player = makePlayer()
    player.freeSlots = 0
    local script, npc = scriptOf(0x2B)
    script.onEventUpdate(player, 1041, 1, npc)
    check('full inventory gives nothing', #player.items, 0)
    check('full inventory messages 6387', player.messages[1].text, 6387)
end

print(string.format('%d passed, %d failed', passed, failed))
os.exit(failed == 0 and 0 or 1)

-----------------------------------
-- Mog Garden Global
-----------------------------------
-- Gathering points, the strongbox, the Mandragora Assistant, the rearing grounds path and the
-- zone-in event, as the retail capture of 2026-12-10 shows them (one visit by a character with
-- every feature at rank 7). Item lists are in mog_garden_data.lua.
--
-- Not shown by any source, and therefore stand-ins:
-- * garden rank progression (the rank is a character variable, default DEFAULT_RANK);
-- * the refill of harvest charges (here: to the rank's maximum at each JST midnight);
-- * the furrow growth time (here: a crop is ready after the next JST midnight);
-- * the furrow state value (0xC0000000 plus minutes since planting) and furrow parameters
--   that the capture shows but does not explain;
-- * the number of items per harvest;
-- * the parameters of an empty or exhausted point other than the furrow.
-----------------------------------
local ID = zones[xi.zone.MOG_GARDEN]
-----------------------------------
xi = xi or {}
xi.mog_garden = xi.mog_garden or {}

xi.mog_garden.data = xi.mog_garden.data or {}
local data = xi.mog_garden.data

xi.mog_garden.DEFAULT_RANK = 7

xi.mog_garden.event =
{
    ZONE_IN        = 1000,
    TO_REARING     = 1086,
    DINGHY_DOCK    = 1015,
    DINGHY_REARING = 1089,
}

xi.mog_garden.option =
{
    CANCEL          = 0x40000000,
    STATUS_RANKS    = 1,
    STATUS_FURROWS  = 11,
    TO_REARING_POS  = 72,
    FURROW_HARVEST  = 18,
    FURROW_PLANT    = 16,
    STRONGBOX_PUT   = 0x80000000,
    MANDRAGORA_LOOK = 9,
}

-- Trigger area of the path to the rearing grounds. The capture shows event 1086 start when the
-- character walked west past x = -31 at z = -13.4 (y 0.7); x = -30.3 had not started it.
xi.mog_garden.REARING_PATH_AREA = 1

-- The capture's 0x00A after Mog Dinghy (rearing grounds) event 1089, option 2.
xi.mog_garden.WESTERN_ADOULIN_DOCK = { x = 7.664, y = -0.750, z = -147.050, rot = 163 }

-- The 0x00A after Mog Dinghy (garden dock) event 1015, option 3: Mogsafe captures WA0jIsIB7V3H
-- (packets 3275 and 9900) and szpNtVsMOnhY (packet 10306) all put the character in the city here,
-- outside the Mog House (MyroomMapNumber 724, not the house's 292).
xi.mog_garden.EASTERN_ADOULIN_DOCK = { x = -56.006, y = -0.650, z = -136.429, rot = 193 }

-----------------------------------
-- Whence I came: Mog Dinghy events 1015 and 1089 option 1, Green Thumb Moogle event 1016
-- option 0xFFB00FF. Retail returns the character to where it entered the garden from
-- (tools/mogsafe/changes/mog_garden_whence_1219, packets read in the commit that added this):
-- * from its own Mog House (c2s 0x05E "zmrq" mode 127): 68 of 68 replies land in the Mog House
--   of that same zone (s2c 0x00A LoginState 1), in San d'Oria, Bastok, Windurst, Jeuno and Adoulin;
-- * from a city NPC event: 8 of 8 land in that city at the position and heading the character had
--   when it left (iTkGl_psXzpL 68399 left from 26.211 -1.000 -52.953 198, and 70584 lands at
--   26.211 -1.000 -52.952 198).
-- The place is kept in char variables, so it outlasts a logout in the garden. No capture shows a
-- login in the garden followed by Whence I came, so whether retail keeps it then is not known.
-- A character with no record (it entered before this record existed) goes to the Mog House of
-- its previous zone, as the Mog Dinghy did before, and when that has none (a relog in the garden
-- makes the garden the previous zone) to the Mog House of its nation (NATION_MOG_HOUSE), never to
-- its home point: no capture shows a home point here.
-----------------------------------
xi.mog_garden.whenceVar =
{
    ZONE = '[MogGarden]WhenceZone', -- zone the garden was entered from; 0: no record
    CITY = '[MogGarden]WhenceCity', -- 1: from the city position below; 0: from the own Mog House
    X    = '[MogGarden]WhenceX',    -- thousandths of a yalm
    Y    = '[MogGarden]WhenceY',
    Z    = '[MogGarden]WhenceZ',
    ROT  = '[MogGarden]WhenceRot',
}

-- No capture shows a character without a known entry. Each nation's zone is the first of LSB's
-- own starting zones for it (src/login/login_helpers.cpp, bastokStartingZones and the others);
-- each has a Mog House.
xi.mog_garden.NATION_MOG_HOUSE =
{
    [xi.nation.SANDORIA] = xi.zone.SOUTHERN_SAN_DORIA,
    [xi.nation.BASTOK]   = xi.zone.BASTOK_MINES,
    [xi.nation.WINDURST] = xi.zone.WINDURST_WATERS,
}

-- The s2c 0x00A on arrival from a city NPC event: x -2.517, heading 207 (iTkGl_psXzpL 12477,
-- after Western Adoulin event 546 option 1). From a Mog House it is x 2.517 (Zone.lua).
xi.mog_garden.CITY_ARRIVAL = { x = -2.517, y = 0.452, z = -5.068, rot = 207 }

-- Called on arrival from the own Mog House in zoneId.
xi.mog_garden.rememberMogHouseEntry = function(player, zoneId)
    local var = xi.mog_garden.whenceVar
    player:setCharVar(var.ZONE, zoneId)
    player:setCharVar(var.CITY, 0)
    player:setCharVar(var.X, 0)
    player:setCharVar(var.Y, 0)
    player:setCharVar(var.Z, 0)
    player:setCharVar(var.ROT, 0)
end

-- Sends the character from where it stands in a city into the garden, remembering that place.
xi.mog_garden.enterFromCity = function(player)
    local var = xi.mog_garden.whenceVar
    player:setCharVar(var.ZONE, player:getZoneID())
    player:setCharVar(var.CITY, 1)
    player:setCharVar(var.X, math.floor(player:getXPos() * 1000 + 0.5))
    player:setCharVar(var.Y, math.floor(player:getYPos() * 1000 + 0.5))
    player:setCharVar(var.Z, math.floor(player:getZPos() * 1000 + 0.5))
    player:setCharVar(var.ROT, player:getRotPos())

    local arrival = xi.mog_garden.CITY_ARRIVAL
    player:setPos(arrival.x, arrival.y, arrival.z, arrival.rot, xi.zone.MOG_GARDEN)
end

-- Whence I came, for every NPC that offers it.
xi.mog_garden.whenceICame = function(player)
    local var    = xi.mog_garden.whenceVar
    local zoneId = player:getCharVar(var.ZONE)

    if zoneId ~= 0 and player:getCharVar(var.CITY) == 1 then
        player:setPos(
            player:getCharVar(var.X) / 1000,
            player:getCharVar(var.Y) / 1000,
            player:getCharVar(var.Z) / 1000,
            player:getCharVar(var.ROT),
            zoneId)
        return
    end

    -- returnToOwnMogHouse refuses a zone without a Mog House or one no map process serves.
    if zoneId ~= 0 and player:returnToOwnMogHouse(zoneId) then
        return
    end

    -- No record: the garden was entered before the record existed. Without a relog since, the
    -- previous zone is still the one whose Mog House the character left.
    if zoneId == 0 and player:returnToOwnMogHouse(player:getPreviousZone()) then
        return
    end

    local nationZone = xi.mog_garden.NATION_MOG_HOUSE[player:getNation()]
    if nationZone and player:returnToOwnMogHouse(nationZone) then
        return
    end

    print(string.format('Mog Garden: no Mog House to return %s to (record zone %d, nation %d)',
        player:getName(), zoneId, player:getNation()))
end

xi.mog_garden.getRank = function(player)
    local rank = player:getCharVar('[MogGarden]Rank')
    if rank < 1 or rank > #data.maxCharges then
        return xi.mog_garden.DEFAULT_RANK
    end

    return rank
end

-- Charges left on a point today. At each new JST day they refill to the rank's maximum.
xi.mog_garden.getCharges = function(player, eventId)
    local today = JstMidnight()
    if player:getCharVar(string.format('[MogGarden]Day%d', eventId)) ~= today then
        player:setCharVar(string.format('[MogGarden]Day%d', eventId), today)
        player:setCharVar(string.format('[MogGarden]Used%d', eventId), 0)
    end

    local max = data.maxCharges[xi.mog_garden.getRank(player)]
    return math.max(0, max - player:getCharVar(string.format('[MogGarden]Used%d', eventId)))
end

-- Picks `count` items from a weighted list { { itemId, weight }, ... }.
xi.mog_garden.pickItems = function(list, count)
    local total = 0
    for _, entry in ipairs(list) do
        total = total + entry[2]
    end

    local picked = {}
    for _ = 1, count do
        local roll = math.randomInt(1, total)
        for _, entry in ipairs(list) do
            roll = roll - entry[2]
            if roll <= 0 then
                table.insert(picked, entry[1])
                break
            end
        end
    end

    return picked
end

-- Gives each item with its own "Obtained: <item>." (6395), as retail does, or 6387 when the
-- inventory is full. Returns the number given.
xi.mog_garden.giveItems = function(player, items)
    local given = 0
    for _, itemId in ipairs(items) do
        if player:getFreeSlotsCount() > 0 and player:addItem(itemId) then
            player:messageSpecial(ID.text.ITEM_OBTAINED, itemId)
            given = given + 1
        else
            player:messageSpecial(ID.text.ITEM_CANNOT_BE_OBTAINED, itemId)
        end
    end

    return given
end

-----------------------------------
-- Zone
-----------------------------------
xi.mog_garden.onInitialize = function(zone)
    -- Hide all NPCs by default
    local npcs = zone:getNPCs()
    if next(npcs) ~= nil then -- Check to see if table is empty
        for _, npc in ipairs(npcs) do
            npc:setStatus(xi.status.DISAPPEAR)
        end

        -- Un-hide default NPCS
        GetNPCByID(ID.npc.GREEN_THUMB_MOOGLE):setStatus(xi.status.NORMAL)
        GetNPCByID(ID.npc.MOG_DINGHY):setStatus(xi.status.NORMAL)
        GetNPCByID(ID.npc.PORTER_MOOGLE):setStatus(xi.status.NORMAL)

        -- Gathering points and both Mog Dinghies (see data.visibleIndices).
        local firstId = ID.npc.GREEN_THUMB_MOOGLE - ID.npc.GREEN_THUMB_MOOGLE % 0x1000
        for _, index in ipairs(data.visibleIndices) do
            local npc = GetNPCByID(firstId + index)
            if npc then
                npc:setStatus(xi.status.NORMAL)
            end
        end
    end

    local area = xi.mog_garden.REARING_PATH_AREA
    zone:registerCuboidTriggerArea(area, -36, -2, -16, -31, 4, -11)
end

xi.mog_garden.onZoneIn = function(player, prevZone)
    xi.mog_garden.returnPendingSeeds(player)

    -- Retail plays event 1000 at each arrival (capture 2026-12-10, and 466 starts in Mogsafe).
    return xi.mog_garden.event.ZONE_IN
end

-- The two status updates of events 1000 and 1086. Option 1: feature ranks, one nibble per
-- feature, with bit 31 set in event 1000 only; then constants whose meaning is not known.
-- Option 11: the three furrows' state, and 600 for a furrow with a ripe crop.
xi.mog_garden.sendStatus = function(player, option, isZoneIn)
    if option == xi.mog_garden.option.STATUS_RANKS then
        local ranks = xi.mog_garden.getRank(player) * 0x111111
        if isZoneIn then
            player:updateEvent(0x80000000 + ranks, 0xFC, 0x2000013, 0, 0, 0, 0x11, 0)
        else
            player:updateEvent(ranks, 0xEC, 0x2000013, 0, 0, 0, 0, 0)
        end
    elseif option == xi.mog_garden.option.STATUS_FURROWS then
        local states = {}
        local ripe   = {}
        for slot = 1, 3 do
            states[slot] = xi.mog_garden.furrowState(player, slot)
            ripe[slot]   = xi.mog_garden.isFurrowRipe(player, slot) and 600 or 0
        end

        player:updateEvent(states[1], states[2], states[3], ripe[1], ripe[2], ripe[3], 0x6464, 0)
    end
end

xi.mog_garden.onTriggerAreaEnter = function(player, triggerArea)
    if triggerArea:getTriggerAreaID() == xi.mog_garden.REARING_PATH_AREA then
        player:startEvent(xi.mog_garden.event.TO_REARING)
    end
end

xi.mog_garden.onEventUpdate = function(player, csid, option, npc)
    if csid == xi.mog_garden.event.ZONE_IN then
        xi.mog_garden.sendStatus(player, option, true)
    elseif csid == xi.mog_garden.event.TO_REARING then
        if option == xi.mog_garden.option.TO_REARING_POS then
            -- The client sends its new place with option 72 (0x05C); the server answers with
            -- these parameters and moves the character there (0x065).
            player:updateEvent(0, 1, 0, 0, 0, 0, 0, 0)
            return 1
        end

        xi.mog_garden.sendStatus(player, option, false)
    end
end

xi.mog_garden.onEventFinish = function(player, csid, option, npc)
end

-----------------------------------
-- Garden Furrow: events 1012-1014 (harvest or look), 1006-1008 (plant after a seed trade).
-----------------------------------
xi.mog_garden.furrowState = function(player, slot)
    local planted = player:getCharVar(string.format('[MogGarden]FurrowTime%d', slot))
    if planted == 0 then
        return 0
    end

    local minutes = math.floor((GetSystemTime() - planted) / 60)
    return 0xC0000000 + math.min(minutes, 0xFFFF)
end

xi.mog_garden.isFurrowRipe = function(player, slot)
    local ripeAt = player:getCharVar(string.format('[MogGarden]FurrowRipe%d', slot))
    return ripeAt ~= 0 and GetSystemTime() >= ripeAt
end

-- A traded seed waits in a char variable until the planting event ends, so a disconnect does not lose it.
local function pendingSeedVar(slot)
    return string.format('[MogGarden]FurrowPending%d', slot)
end

-- Gives back each seed whose planting event never ended (a disconnect); a seed that does not fit waits.
xi.mog_garden.returnPendingSeeds = function(player)
    for slot = 1, 3 do
        local seed = player:getCharVar(pendingSeedVar(slot))
        if seed ~= 0 and xi.mog_garden.giveItems(player, { seed }) > 0 then
            player:setCharVar(pendingSeedVar(slot), 0)
        end
    end
end

xi.mog_garden.furrowOnTrigger = function(player, npc)
    xi.mog_garden.returnPendingSeeds(player)
    local point = data.points[npc:getID() % 0x1000]
    local slot  = point.slot
    local seed  = player:getCharVar(string.format('[MogGarden]FurrowSeed%d', slot))
    local head  = 0x640000 + xi.mog_garden.getRank(player)

    if seed == 0 then
        -- Capture: an empty furrow after the harvest.
        player:startEvent(point.harvestEvent, head, 0, 0, 0, 0, 0, 0, 1)
    elseif xi.mog_garden.isFurrowRipe(player, slot) then
        -- Capture: [rank | 0x640000, seed, 0, 0, 1, state, 600, 4].
        player:startEvent(point.harvestEvent, head, seed, 0, 0, 1, xi.mog_garden.furrowState(player, slot), 600, 4)
    else
        player:startEvent(point.harvestEvent, head, seed, 0, 0, 0, xi.mog_garden.furrowState(player, slot), 0, 4)
    end
end

xi.mog_garden.furrowOnTrade = function(player, npc, trade)
    xi.mog_garden.returnPendingSeeds(player)
    local point = data.points[npc:getID() % 0x1000]
    local slot  = point.slot
    if
        player:getCharVar(string.format('[MogGarden]FurrowSeed%d', slot)) ~= 0 or
        player:getCharVar(pendingSeedVar(slot)) ~= 0
    then
        return
    end

    if trade:getItemCount() ~= 1 then
        return
    end

    local seed = trade:getItemId(0)
    if not data.crops[seed] then
        return
    end

    -- Retail removes the seed at the trade, before the event starts (0x01E at the 0x036).
    player:setCharVar(pendingSeedVar(slot), seed)
    player:confirmTrade()
    -- Capture: [seed, 242, 0, 0, 3, 0xC00003CB, 0, 100]; 242 and 3 are not explained.
    player:startEvent(point.plantEvent, seed, 0, 0, 0, 3, 0xC0000000, 0, 100)
end

xi.mog_garden.furrowOnEventUpdate = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if
        csid ~= point.harvestEvent or
        option ~= xi.mog_garden.option.FURROW_HARVEST
    then
        return
    end

    local slot = point.slot
    local seed = player:getCharVar(string.format('[MogGarden]FurrowSeed%d', slot))
    if seed == 0 or not xi.mog_garden.isFurrowRipe(player, slot) then
        player:updateEvent(0, 0, 0, 0, 0, 0, 0, 0)
        return
    end

    -- Capture: 3 items at rank 7.
    local count = 1 + math.floor(xi.mog_garden.getRank(player) / 3)
    xi.mog_garden.giveItems(player, xi.mog_garden.pickItems(data.crops[seed], count))
    player:setCharVar(string.format('[MogGarden]FurrowSeed%d', slot), 0)
    player:setCharVar(string.format('[MogGarden]FurrowTime%d', slot), 0)
    player:setCharVar(string.format('[MogGarden]FurrowRipe%d', slot), 0)
    player:updateEvent(0, 0, 0, 0, 0, 0, 0, 0)
end

xi.mog_garden.furrowOnEventFinish = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid ~= point.plantEvent then
        return
    end

    local seed = player:getCharVar(pendingSeedVar(point.slot))
    if seed == 0 then
        return
    end

    player:setCharVar(pendingSeedVar(point.slot), 0)

    if option == xi.mog_garden.option.FURROW_PLANT then
        player:setCharVar(string.format('[MogGarden]FurrowSeed%d', point.slot), seed)
        player:setCharVar(string.format('[MogGarden]FurrowTime%d', point.slot), GetSystemTime())
        player:setCharVar(string.format('[MogGarden]FurrowRipe%d', point.slot), JstMidnight())
    else
        -- Not in the capture: a cancelled planting gives the seed back.
        xi.mog_garden.giveItems(player, { seed })
    end
end

-----------------------------------
-- Arboreal Grove (1017-1024) and Mineral Vein (1041-1048): one harvest per update.
-- Capture start: [rank, 0, charges, ...]; update after a harvest: [0, 0, 0, charges - 1].
-----------------------------------
xi.mog_garden.harvestOnTrigger = function(player, npc)
    local point = data.points[npc:getID() % 0x1000]
    player:startEvent(point.event, xi.mog_garden.getRank(player), 0, xi.mog_garden.getCharges(player, point.event), 0, 0, 0, 0, 0)
end

xi.mog_garden.harvestOnEventUpdate = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid ~= point.event or option == xi.mog_garden.option.CANCEL then
        return
    end

    local charges = xi.mog_garden.getCharges(player, point.event)
    if charges > 0 then
        -- Capture: 2 items per harvest at rank 7.
        local count = xi.mog_garden.getRank(player) >= 5 and 2 or 1
        xi.mog_garden.giveItems(player, xi.mog_garden.pickItems(data.items[point.event], count))
        local used = string.format('[MogGarden]Used%d', point.event)
        player:setCharVar(used, player:getCharVar(used) + 1)
        charges = charges - 1
    end

    player:updateEvent(0, 0, 0, charges, 0, 0, 0, 0)
end

-----------------------------------
-- Pond Dredger (1003) and Coastal Fishing Net (1005): the catch comes at the event's end.
-----------------------------------
xi.mog_garden.catchOnTrigger = function(player, npc)
    local point = data.points[npc:getID() % 0x1000]
    player:setLocalVar('[MogGarden]Caught', 0)
    player:startEvent(point.event, xi.mog_garden.getRank(player), 0, 0, 0, 0, 0, 0, 0)
end

xi.mog_garden.giveCatch = function(player, eventId)
    if
        player:getLocalVar('[MogGarden]Caught') ~= 0 or
        player:getCharVar(string.format('[MogGarden]Done%d', eventId)) == JstMidnight()
    then
        return
    end

    player:setLocalVar('[MogGarden]Caught', 1)
    player:setCharVar(string.format('[MogGarden]Done%d', eventId), JstMidnight())
    -- Capture: 8 items at rank 7.
    xi.mog_garden.giveItems(player, xi.mog_garden.pickItems(data.items[eventId], xi.mog_garden.getRank(player) + 1))
end

xi.mog_garden.catchOnEventUpdate = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid ~= point.event or option == xi.mog_garden.option.CANCEL then
        return
    end

    xi.mog_garden.giveCatch(player, point.event)
    player:updateEvent(0, 0, 0, 0, 0, 0, 0, 0)
end

xi.mog_garden.catchOnEventFinish = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid ~= point.event or option == xi.mog_garden.option.CANCEL then
        return
    end

    xi.mog_garden.giveCatch(player, point.event)
end

-----------------------------------
-- Flotsam (1065): event without parameters; one item at the update.
-----------------------------------
xi.mog_garden.flotsamOnTrigger = function(player, npc)
    local point = data.points[npc:getID() % 0x1000]
    if player:getCharVar(string.format('[MogGarden]Done%d', point.event)) == JstMidnight() then
        player:messageSpecial(ID.text.NOTHING_OUT_OF_ORDINARY)
        return
    end

    player:startEvent(point.event)
end

xi.mog_garden.flotsamOnEventUpdate = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid ~= point.event or option == xi.mog_garden.option.CANCEL then
        return
    end

    -- Retail answered both of the client's two update requests (two 6395 lines) but gave
    -- one item; the day flag gives it once.
    if player:getCharVar(string.format('[MogGarden]Done%d', point.event)) ~= JstMidnight() then
        player:setCharVar(string.format('[MogGarden]Done%d', point.event), JstMidnight())
        xi.mog_garden.giveItems(player, xi.mog_garden.pickItems(data.items[point.event], 1))
    end

    player:updateEvent(0, 0, 0, 0, 0, 0, 0, 0)
end

-----------------------------------
-- Garden Strongbox (1073): stores gil.
-- Capture: start [stored gil, ...]; option 0x80000000 + n puts n gil in, update [1, n];
-- option n takes n gil out, message 6397 "Obtained <n> gil.", update [2, ...].
-----------------------------------
xi.mog_garden.strongboxOnTrigger = function(player, npc)
    local point = data.points[npc:getID() % 0x1000]
    player:startEvent(point.event, player:getCharVar('[MogGarden]StrongboxGil'), 0, 0, 0, 0, 0, 0, 0)
end

xi.mog_garden.strongboxOnEventUpdate = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid ~= point.event or option == xi.mog_garden.option.CANCEL then
        return
    end

    local stored = player:getCharVar('[MogGarden]StrongboxGil')
    if option >= xi.mog_garden.option.STRONGBOX_PUT then
        local amount = option - xi.mog_garden.option.STRONGBOX_PUT
        if amount > 0 and amount <= player:getGil() then
            player:delGil(amount)
            player:setCharVar('[MogGarden]StrongboxGil', stored + amount)
            player:updateEvent(1, amount, 0, 0, 0, 0, 0, 0)
            return
        end
    elseif option > 0 and option <= stored then
        player:addGil(option)
        player:setCharVar('[MogGarden]StrongboxGil', stored - option)
        -- Retail sends a second number (11358851 in the capture) that is not explained.
        player:messageSpecial(ID.text.GIL_OBTAINED_NOSOUND, option)
        player:updateEvent(2, option, 0, 0, 0, 0, 0, 0)
        return
    end

    player:updateEvent(0, 0, 0, 0, 0, 0, 0, 0)
end

-----------------------------------
-- Mandragora Assistant (2077). The capture shows one look (option 9) and a cancel; what the
-- NPC offers is not known, so this sends the captured parameters and gives nothing.
-----------------------------------
xi.mog_garden.MANDRAGORA_FLAGS = 0xF8000DA0

xi.mog_garden.mandragoraOnTrigger = function(player, npc)
    local point = data.points[npc:getID() % 0x1000]
    player:startEvent(point.event, xi.mog_garden.MANDRAGORA_FLAGS, 0, 4, 0, 0, player:getGil(), 3, 0)
end

xi.mog_garden.mandragoraOnEventUpdate = function(player, csid, option, npc)
    local point = data.points[npc:getID() % 0x1000]
    if csid == point.event and option == xi.mog_garden.option.MANDRAGORA_LOOK then
        player:updateEvent(xi.mog_garden.MANDRAGORA_FLAGS, 2, 0, 0, 0, player:getGil(), 0, 0)
    end
end

-----------------------------------
-- Town life: the engine. modules/local/lua/town_life.lua hooks it into the server.
--
-- People in the town areas, made by the server as NPCs with a full character look:
--   * adventurers: the ambient crowds, ported from XI: Forever Offline by Hurami89
--     (https://github.com/Hurami89/xi-forever-offline-server, commit bbda0afa46,
--     modules/custom/lua/crowds.lua). GPL-3.0, the same as this project. They rest by the Home Points,
--     browse the Auction House, stand by the shops, walk between them, meet, and come and go through
--     the zone lines and Mog House doors.
--   * townspeople (new here): families of one or two adults and one to three children who come out
--     of the Mog House and stroll together; children at play in squares by day; people with a role
--     who walk from their Mog House to work, also into the next area, and back home in the evening.
--     Everyone in town goes home at the end of their hours.
--
-- What happens where comes from towns.lua (per area plan), spots_<town>.lua (crowd spots), gates.lua
-- (zone lines and Mog House doors) and looks.lua (looks). Where someone should be is a function of the
-- Vana'diel time only, so an area served by another map process shows the same person at the same hour.
--
-- An area's people are made when a player is in it, at most HARD_CAP of them, and removed when it has
-- been empty for EMPTY_DESPAWN seconds. They are purely visual: no events, no messages, no quests.
-- Changed from the original: era looks and jobs from this server's own tables; no chat, field
-- parties, bot players, launcher settings or marked spots; despawning relies on this server's despawn
-- of released NPCs (src/map/zone_entities.cpp npcTick), so the original's name hiding is not needed;
-- internal names are reused, so the per-name script cache does not grow with every arrival.
-----------------------------------
local engine = {}

engine.HARD_CAP      = 40    -- people of all kinds per area (dynamic entity ids are shared with pets and trusts)
engine.EMPTY_DESPAWN = 300   -- seconds an area must be empty before its people are removed
engine.TICK_MS       = 10000 -- ms between two plans of an area (driven by the players in it)
engine.THINK_MIN     = 8000  -- ms between two decisions of an adventurer or a worker
engine.THINK_MAX     = 25000
engine.WALK_CHECK    = 3000  -- ms between checks while someone walks
engine.GROUP_CHECK   = 2000  -- ms between two looks of a family's leader at its family
engine.PLAY_MIN      = 2500  -- ms between two moves of a child at play
engine.PLAY_MAX      = 6000
engine.NEAR_PLAYER   = 5     -- yalms: an adventurer this close may notice you
engine.WALK_RANGE    = 80    -- yalms: most walks go to a spot this close
engine.FAMILY_RANGE  = 60    -- yalms: a family strolls to a place this close
engine.GATE_REACHED  = 4     -- yalms: this close to a door or zone line counts as through it
engine.LEAVE_RANGE   = 150   -- yalms: someone leaving walks only to a zone line or door this close
engine.GIVE_UP       = 150   -- seconds on the way out before someone leaves where it stands
engine.WALK_GIVE_UP  = 120   -- seconds an adventurer walks to a spot before it stops where it is
engine.LAG_WAIT      = 5     -- yalms: a family's leader waits while one of its family is further behind
engine.WAIT_LIMIT    = 15    -- seconds the leader waits; then anyone still behind is put at its place
engine.DOOR_WAIT     = 20    -- seconds the rest of a family has to reach the door after the leader went in
engine.ENTITY_FLAGS  = 27    -- the flags of the townspeople in npcs.yaml
engine.NAV_EDGE_ERROR = 0.5  -- yalms: largest error of the town navmeshes' simplified edges (rebuildNav)

local data  = {}
local areas = {} -- [zone id] = area
local nav   = nil
local forcedOff = false
local tickTokens = {} -- [player id] = the token of its tick loop

engine.areas = areas

-----------------------------------
-- Data
-----------------------------------
local function loadData(given)
    given = given or {}
    data.towns = given.towns or require('modules/local/lua/town_life/towns')
    data.gates = given.gates or require('modules/local/lua/town_life/gates')
    data.looks = given.looks or require('modules/local/lua/town_life/looks')
    data.spots = {}
    for zoneId, town in pairs(data.towns) do
        if type(zoneId) == 'number' then
            local all = given.spots and given.spots[town.spots] or require(string.format('modules/local/lua/town_life/spots_%s', town.spots))
            data.spots[zoneId] = all[zoneId] or {}
        end
    end

    data.obstacles = given.obstacles or require('modules/local/lua/town_life/obstacles')
    nav = given.nav or require('modules/local/lua/town_life/nav_guard')
end

engine.setup = function(given)
    for zoneId in pairs(areas) do
        areas[zoneId] = nil
    end

    forcedOff = false
    loadData(given)
end

-- the setting (settings/default/main.lua TOWN_LIFE; XI_MAIN_TOWN_LIFE=1 arrives as a number)
engine.isOn = function()
    if forcedOff then
        return false
    end

    local main  = xi.settings and xi.settings.main
    local value = main and main.TOWN_LIFE
    return value == true or value == 1
end

engine.setForcedOff = function(off)
    forcedOff = off
end

-----------------------------------
-- Obstacles: what stands in a town without being in its navmesh
-----------------------------------
-- The navmeshes are baked from the zones' collision, which lacks market stall counters, tables, crates,
-- barrels and the event decorations the server spawns as NPCs (the Starlight Celebration trees): a path
-- went straight through them. obstacles.lua (tools/town_life/build_town_life_obstacles.py) has the boxes
-- of the zones' own drawn things and of the decoration models; the town areas' navmeshes are baked again
-- with them, the decorations only while their event shows them. Every walk, spot and place then keeps
-- out of them, as everything else the navmesh lacks.
-- the boxes of the event decorations shown in a zone: { x1, z1, x2, z2, y } around each model's base,
-- turned by the decoration's rotation (as town_life_obstacles.py place())
local function decorationBoxes(zoneId)
    local out = {}
    for _, event in pairs(xi.events or {}) do
        for _, id in ipairs(type(event) == 'table' and event.entities or {}) do
            local npc   = GetNPCByID(id)
            local boxes = npc and npc:getZoneID() == zoneId and npc:getStatus() == xi.status.NORMAL and data.obstacles.models[npc:getModelId()]
            if boxes then
                local pos = npc:getPos()
                local a   = (pos.rot or 0) / 256 * 2 * math.pi
                local ca, sa = math.cos(a), math.sin(a)
                for _, b in ipairs(boxes) do
                    local x1, z1, x2, z2 = math.huge, math.huge, -math.huge, -math.huge
                    for _, c in ipairs({ { b[1], b[2] }, { b[3], b[2] }, { b[1], b[4] }, { b[3], b[4] } }) do
                        local x = pos.x + c[1] * ca + c[2] * sa
                        local z = pos.z - c[1] * sa + c[2] * ca
                        x1, z1, x2, z2 = math.min(x1, x), math.min(z1, z), math.max(x2, x), math.max(z2, z)
                    end

                    table.insert(out, { x1, z1, x2, z2, pos.y })
                end
            end
        end
    end

    return out
end

engine.decorationBoxes = decorationBoxes

-- Hands a town area its obstacles: the zone's own and the decorations shown now, or none while town
-- life is off. The server keeps them for every bake of the area (a GM rebuild included), bakes again
-- only when they changed (or the last bake of them failed), and never writes a navmesh with them to
-- the shared navmeshes/<Zone>.nav: a server started with town life off has the plain navmesh.
-- Returns true when a bake was started; the area keeps its old navmesh until the new one is in.
local function setBlockers(zone, zoneId)
    local blockers = {}
    if engine.isOn() then
        for _, b in ipairs(data.obstacles.static[zoneId] or {}) do
            table.insert(blockers, b)
        end

        for _, b in ipairs(decorationBoxes(zoneId)) do
            table.insert(blockers, b)
        end
    end

    -- contours kept within half a yalm of the marked cells: with the default 1.3 a thin obstacle
    -- (a counter a yalm and a half deep) can be cut across by a simplified edge
    return zone:setNavmeshBlockers(blockers, { maxSimplificationError = engine.NAV_EDGE_ERROR })
end

-- every town area (at start, when the seasonal events change, and when town life is turned off)
engine.rebuildNav = function()
    local baked = 0
    for zoneId in pairs(data.towns) do
        local zone = type(zoneId) == 'number' and GetZone(zoneId)
        if zone and setBlockers(zone, zoneId) then
            baked = baked + 1
        end
    end

    return baked
end

engine.hasTown = function(zoneId)
    return data.towns ~= nil and type(zoneId) == 'number' and data.towns[zoneId] ~= nil
end

-----------------------------------
-- Helpers
-----------------------------------
local function pickWeighted(weights)
    local keys = {}
    for key in pairs(weights) do
        table.insert(keys, key)
    end

    table.sort(keys)
    local total = 0
    for _, key in ipairs(keys) do
        total = total + weights[key]
    end

    local roll = math.randomFloat(0, total)
    for _, key in ipairs(keys) do
        roll = roll - weights[key]
        if roll <= 0 then
            return key
        end
    end

    return keys[#keys]
end

local function dist2(ax, az, bx, bz)
    return (ax - bx) * (ax - bx) + (az - bz) * (az - bz)
end

-- A draw: draw(n) gives 1 to n. With a key it is a small deterministic generator, so a role is the same
-- person in every area and on every day; without one it is math.random.
local function drawFor(key)
    if key == nil then
        return function(n)
            return math.random(1, n)
        end
    end

    local h = 2166136261
    for i = 1, #key do
        h = (h * 16777619 + string.byte(key, i)) % 4294967296
    end

    return function(n)
        h = (h * 1103515245 + 12345) % 2147483648
        return h % n + 1
    end
end

-----------------------------------
-- Names
-----------------------------------
local nameParts =
{
    hume   =
    {
        { 'Al', 'Bran', 'Cas', 'Dor', 'Ed', 'Fen', 'Gar', 'Hal', 'Jor', 'Kel', 'Lor', 'Mar', 'Nor', 'Os', 'Per', 'Ral', 'Sev', 'Tor', 'Val', 'Wil', 'Ari', 'Bel', 'Cyr', 'Dan' },
        { 'an', 'en', 'in', 'ius', 'or', 'ik', 'as', 'ric', 'ton', 'ley', 'ard', 'wyn', 'a', 'ia', 'ette', 'el' },
    },
    elvaan =
    {
        { 'Aure', 'Celes', 'Fere', 'Rau', 'Vala', 'Ghis', 'Mira', 'Thal', 'Euge', 'Ande', 'Lisa', 'Bene', 'Clau', 'Pier' },
        { 'lien', 'mont', 'rine', 'ault', 'oix', 'aine', 'bert', 'deau', 'lois', 'gard', 'ette', 'mand' },
    },
    taru   =
    {
        { 'Pa', 'Ku', 'Mi', 'To', 'Ra', 'Shi', 'Ya', 'Po', 'Ki', 'Na', 'Ta', 'Chu', 'Ma', 'Pu' },
        { 'ta', 'pi', 'mi', 'to', 'ra', 'ko', 'po', 'ri', 'ya', 'nu' },
    },
    mithra =
    {
        { 'Mi', 'Nya', 'Shi', 'La', 'Ra', 'Sa', 'Fu', 'Ka', 'Ze', 'Yo' },
        { 'na', 'ri', 'sha', 'ya', 'lia', 'ko', 'mya', 'ra', 'nell', 'tri' },
    },
    galka  =
    {
        { 'Grun', 'Thor', 'Brak', 'Durg', 'Mog', 'Kar', 'Hrok', 'Volg', 'Zun', 'Bor' },
        { 'ok', 'an', 'ur', 'ath', 'ag', 'om', 'ek', 'ul', 'ar', 'ug' },
    },
}

-- The look races of the town's child NPCs (data/zones/*/npcs.yaml; not in xi.race). Sizes measured from
-- the exported parts; girl and boy inferred from the names of the NPCs that use them.
local childRace =
{
    MITHRA = 29,
    GIRL   = 30,
    BOY    = 31,
}

engine.childRace = childRace

-- name style of each look race
local raceStyle =
{
    [xi.race.HUME_M]   = 'hume',
    [xi.race.HUME_F]   = 'hume',
    [xi.race.ELVAAN_M] = 'elvaan',
    [xi.race.ELVAAN_F] = 'elvaan',
    [xi.race.TARU_M]   = 'taru',
    [xi.race.TARU_F]   = 'taru',
    [xi.race.MITHRA]   = 'mithra',
    [xi.race.GALKA]    = 'galka',
    [childRace.MITHRA] = 'mithra',
    [childRace.GIRL]   = 'elvaan',
    [childRace.BOY]    = 'elvaan',
}
local adventurerRaces =
{
    [xi.race.HUME_M]   = 16,
    [xi.race.HUME_F]   = 14,
    [xi.race.ELVAAN_M] = 14,
    [xi.race.ELVAAN_F] = 10,
    [xi.race.TARU_M]   = 14,
    [xi.race.TARU_F]   = 12,
    [xi.race.MITHRA]   = 12,
    [xi.race.GALKA]    = 8,
}

-- draw(n) gives 1..n: math.random for the crowd, a seeded generator for a role
local function makeName(race, used, draw)
    local style = raceStyle[race] or 'hume'
    local parts = nameParts[style]
    for _ = 1, 20 do
        local a = parts[1][draw(#parts[1])]
        local b = parts[2][draw(#parts[2])]
        local name
        if style == 'taru' then
            name = draw(2) == 1 and string.format('%s%s%s', a, string.lower(a), b) or string.format('%s%s%s', a, b, string.lower(b))
        else
            name = string.format('%s%s', a, b)
            local extra = parts[2][draw(#parts[2])]
            if draw(4) == 1 and not name:find(extra, 1, true) then
                name = string.format('%s%s', name, extra)
            end
        end

        name = string.sub(name, 1, 15)
        if #name >= 3 and not used[name] then
            used[name] = true
            return name
        end
    end

    return nil
end

-----------------------------------
-- Looks
-----------------------------------
local baseJobs  = { 'WAR', 'MNK', 'WHM', 'BLM', 'RDM', 'THF' }
local extraJobs = { 'PLD', 'DRK', 'BST', 'BRD', 'RNG', 'SAM', 'NIN', 'DRG', 'SMN', 'BLU', 'COR', 'PUP', 'DNC', 'SCH', 'GEO', 'RUN' }

-- a townsperson of this race: the gear of one of the town's own townspeople, a face of 0 to 15
local function citizenLook(race, draw)
    local list = data.looks.citizens[race]
    if not list or #list == 0 then
        return nil
    end

    return string.format('0x0100%02X%02X%s', draw(16) - 1, race, list[draw(#list)])
end

-- a child: the whole look of one of the town's child NPCs (only their parts exist for these races)
local function childLook(race)
    local list = data.looks.children[race]
    if not list or #list == 0 then
        return nil
    end

    local child = list[math.random(1, #list)]
    return string.format('0x0100%02X%02X%s', child.face, race, child.gear)
end

-- the same name and look for a role in every area
local function roleIdentity(role)
    local draw = drawFor(role.key)
    local used = {}
    local name = makeName(role.race, used, draw)
    return name, citizenLook(role.race, draw)
end

engine.roleIdentity = roleIdentity

local function childRaceFor(parentRace)
    if
        parentRace == xi.race.MITHRA and
        data.looks.children[childRace.MITHRA] and
        #data.looks.children[childRace.MITHRA] > 0
    then
        return childRace.MITHRA
    end

    return math.randomFloat(0, 1) < 0.5 and childRace.GIRL or childRace.BOY
end

-----------------------------------
-- Areas, spots and gates
-----------------------------------
local function buildSpots(zoneId)
    local raw, kept = {}, {}
    for i, s in ipairs(data.spots[zoneId] or {}) do
        table.insert(raw, { src = i, kind = s.kind, x = s.x, y = s.y, z = s.z, rot = s.rot })
        local x, y, z, how = nav.snap(zoneId, s, nil, 'goal')
        if how ~= 'failed' then
            table.insert(kept, { src = i, kind = s.kind, x = x, y = y, z = z, rot = s.rot })
        end
    end

    -- (from the original) more than half dropped: the check is not trusted in this area
    if #kept * 2 >= #raw then
        return kept
    end

    return raw
end

local function buildGates(zoneId)
    local exits, doors = {}, {}
    for _, g in ipairs(data.gates[zoneId] or {}) do
        if g.px then
            local x, y, z, how = nav.snap(zoneId, { x = g.px, y = g.py, z = g.pz }, nil, 'goal')
            if how ~= 'failed' then
                -- facing as someone who has just come in here (arot is the facing in the other area)
                local spot = { to = g.to, x = x, y = y, z = z, rot = g.prot }
                if g.to == zoneId then
                    table.insert(doors, spot)
                else
                    table.insert(exits, spot)
                end
            end
        end
    end

    return { exits = exits, doors = doors }
end

local function areaOf(zoneId)
    local area = areas[zoneId]
    if area then
        return area
    end

    local zone = GetZone(zoneId)
    area =
    {
        zoneId      = zoneId,
        navGen      = zone and zone:getNavmeshGeneration(), -- the navmesh its spots, gates and play centres are on
        members     = {},  -- [npc id] = person
        count       = 0,
        advCount    = 0,
        usedNames   = {},
        slots       = {},  -- internal name numbers in use
        spots       = buildSpots(zoneId),
        gates       = buildGates(zoneId),
        families    = {},  -- [family plan index] = group
        play        = {},  -- [play area index] = group
        playAt      = {},  -- [play area index] = its centre on the walking map, or false
        roles       = {},  -- [role key] = person
        roleDone    = {},  -- [role key] = phase name it has finished here
        folkWanted  = 0,
        emptySince  = nil,
        lastTick    = nil,
        filled      = false,
    }
    -- the roles' names are theirs alone: no one else in the area may take one while a role is away
    for _, role in ipairs(data.towns.roles or {}) do
        local name = roleIdentity(role)
        if name then
            area.usedNames[name] = true
        end
    end

    areas[zoneId] = area
    return area
end

local function freeSpots(area, kind)
    local out = {}
    for _, s in ipairs(area.spots) do
        if not s.taken and (kind == nil or s.kind == kind) then
            table.insert(out, s)
        end
    end

    return out
end

local function takeSpot(person, spot)
    if person.spot then
        person.spot.taken = nil
    end

    person.spot = spot
    if spot then
        spot.taken = person.serial
    end
end

local function nearest(list, x, z)
    local best, bestD
    for _, s in ipairs(list) do
        local d = dist2(x, z, s.x, s.z)
        if bestD == nil or d < bestD then
            best, bestD = s, d
        end
    end

    return best
end

local function exitTowards(area, toZone)
    for _, g in ipairs(area.gates.exits) do
        if g.to == toZone then
            return g
        end
    end

    return nil
end

-- The play area's centre put on the walking map, once per area; false when there is no ground near it
-- (the area is not used then). Points in the area are snapped with this centre as their anchor, and an
-- anchor must be on the map: the snap falls back to it.
local function playCentre(area, index, pa)
    if area.playAt[index] == nil then
        local x, y, z, how = nav.snap(area.zoneId, pa, nil, 'goal')
        area.playAt[index] = how ~= 'failed' and { x = x, y = y, z = z, radius = pa.radius, from = pa.from, to = pa.to } or false
    end

    return area.playAt[index]
end

-- A new navmesh is in (its obstacles changed): the spots, gates and play centres are put on it again.
-- People keep their spot when it is still on the walking map; the others choose another one when they
-- next think. Groups at play get their area's new centre.
local function moveToNavmesh(area, generation)
    area.navGen = generation
    area.spots  = buildSpots(area.zoneId)
    area.gates  = buildGates(area.zoneId)
    area.playAt = {}

    local bySource = {}
    for _, s in ipairs(area.spots) do
        bySource[s.src] = s
    end

    for _, person in pairs(area.members) do
        if person.spot then
            takeSpot(person, bySource[person.spot.src])
        end
    end

    local town = data.towns[area.zoneId]
    for index, group in pairs(area.play) do
        group.window = playCentre(area, index, town.play[index]) or group.window
    end
end

-----------------------------------
-- Making and removing people
-----------------------------------
local think -- forward

local function schedule(npc, person, ms)
    npc:timer(ms or math.random(engine.THINK_MIN, engine.THINK_MAX), function(n)
        think(n, person)
    end)
end

local function onPersonTrigger(player, npc)
    local area   = areas[npc:getZoneID()]
    local person = area and area.members[npc:getID()]
    if person and person.state ~= 'rest' then
        npc:lookAt(player:getPos())
    end

    -- a motion only: no chat line, no event window
    local wave = person and person.kind == 'child' and xi.emote.WAVE or (math.randomFloat(0, 1) < 0.5 and xi.emote.WAVE or xi.emote.BOW)
    npc:sendEmote(player, wave, xi.emoteMode.MOTION, false)
end

-- The lowest internal name number free in this area. Every name has an entry in the server's script
-- cache (xi.zones.<zone>.npcs.DE_<name>), so reusing names keeps that cache at the area's size.
local function takeSlot(area)
    local n = 1
    while area.slots[n] do
        n = n + 1
    end

    area.slots[n] = true
    return n
end

-- p: kind, name, look, x, y, z, rot, speed, group, role. nil when the area is full or the insert fails.
local function spawnPerson(zone, area, p)
    if area.count >= engine.HARD_CAP or p.look == nil or p.name == nil then
        return nil
    end

    local slot = takeSlot(area)
    local npc  = zone:insertDynamicEntity({
        objtype              = xi.objType.NPC,
        name                 = string.format('TownLife%d', slot),
        packetName           = p.name,
        look                 = p.look,
        x                    = p.x,
        y                    = p.y,
        z                    = p.z,
        rotation             = p.rot or math.random(0, 255),
        widescan             = 0,
        entityFlags          = engine.ENTITY_FLAGS,
        releaseIdOnDisappear = true,
        onTrigger            = onPersonTrigger,
    })

    if npc == nil then
        area.slots[slot] = nil
        return nil
    end

    -- the path finder; before any timer, as it replaces the NPC's AI and its queued timers with it
    npc:initNpcAi()
    if p.speed then
        npc:setBaseSpeed(p.speed)
    end

    local person =
    {
        id     = npc:getID(),
        kind   = p.kind,
        name   = p.name,
        serial = npc:getID(),
        slot   = slot,
        x      = p.x,
        z      = p.z,
        group  = p.group,
        role   = p.role,
        state  = p.state or 'idle',
    }
    area.members[person.id] = person
    area.count = area.count + 1
    if person.kind == 'adventurer' then
        area.advCount = area.advCount + 1
    end

    return npc, person
end

-- how: 'fade' (the disappear effect, then gone) or 'door' (gone at once: through a door or zone line)
local function removePerson(npc, area, person, how, after)
    if area.members[person.id] ~= person then
        return
    end

    -- out of every plan at once; counted (cap) until its entity is gone
    area.members[person.id] = nil
    local function uncount()
        area.count = area.count - 1
        if person.kind == 'adventurer' then
            area.advCount = area.advCount - 1
        end

        area.slots[person.slot] = nil
    end

    if person.kind ~= 'worker' then
        area.usedNames[person.name] = nil
    end

    if person.role and area.roles[person.role.key] == person then
        area.roles[person.role.key] = nil
    end

    takeSpot(person, nil)
    person.gone = true
    nav.forget(person.id)
    npc:clearPath()

    -- DISAPPEAR on a releaseIdOnDisappear NPC despawns it for every player, deletes it and frees its id
    if how == 'fade' then
        npc:entityAnimationPacket(xi.animationString.STATUS_DISAPPEAR)
        npc:timer(1500, function(n)
            n:setStatus(xi.status.DISAPPEAR)
            uncount()
            if after then
                after()
            end
        end)
    else
        npc:setStatus(xi.status.DISAPPEAR)
        uncount()
        if after then
            after()
        end
    end
end

local function removeGroup(area, group, how)
    for _, person in ipairs(group.members) do
        if not person.gone then
            local npc = GetNPCByID(person.id)
            if npc then
                removePerson(npc, area, person, how)
            end
        end
    end

    group.gone = true
    if group.plan == 'family' and area.families[group.index] == group then
        area.families[group.index] = nil
    elseif group.plan == 'play' and area.play[group.index] == group then
        area.play[group.index] = nil
    end
end

-- removes one person of a group; the group goes when its last person has gone
local function leaveGroup(area, person)
    local group = person.group
    if not group then
        return
    end

    for _, other in ipairs(group.members) do
        if not other.gone then
            return
        end
    end

    removeGroup(area, group, 'door')
end

local function despawnAll(zoneId)
    local area = areas[zoneId]
    if not area then
        return 0
    end

    local removed = 0
    for id, person in pairs(area.members) do
        local npc = GetNPCByID(id)
        if npc then
            removePerson(npc, area, person, 'door')
            removed = removed + 1
        else
            area.members[id] = nil
        end
    end

    areas[zoneId] = nil
    return removed
end

engine.despawnAll = despawnAll

engine.removeAll = function()
    local removed = 0
    for zoneId in pairs(areas) do
        removed = removed + despawnAll(zoneId)
    end

    return removed
end

-- Every walk goes through here: the goal is put on the walking map first. False (and no walk) when
-- there is no walkable ground near the goal.
local function goTo(npc, person, x, y, z, anchor)
    local gx, gy, gz, how = nav.snap(npc, { x = x, y = y, z = z }, anchor, anchor and 'anchor' or 'goal')
    if how == 'failed' then
        return false
    end

    person.goal = { x = gx, y = gy, z = gz }
    person.walkStarted = GetSystemTime()
    person.stuck, person.lastX, person.lastZ = 0, nil, nil
    npc:pathTo(gx, gy, gz)
    return true
end

local function reached(npc, goal, within)
    local pos = npc:getPos()
    return goal ~= nil and dist2(pos.x, pos.z, goal.x, goal.z) <= within * within
end

-- three looks in a row without getting anywhere: it is caught on something
local function walkStuck(npc, person)
    local pos = npc:getPos()
    if person.lastX and dist2(pos.x, pos.z, person.lastX, person.lastZ) < 0.25 then
        person.stuck = (person.stuck or 0) + 1
    else
        person.stuck = 0
    end

    person.lastX, person.lastZ = pos.x, pos.z
    return person.stuck >= 3
end

-- the common start of a think: nil when this person has nothing to do now
local function prelude(npc, person)
    if person.gone then
        return nil
    end

    local zoneId = npc:getZoneID()
    local area   = areas[zoneId]
    if not area or area.members[npc:getID()] ~= person then
        return nil -- the area was rebuilt or removed
    end

    if #npc:getZone():getPlayers() == 0 then
        area.emptySince = area.emptySince or GetSystemTime()
        if GetSystemTime() - area.emptySince >= engine.EMPTY_DESPAWN then
            despawnAll(zoneId)
            return nil
        end

        schedule(npc, person, 20000) -- nobody to see them: wait
        return nil
    end

    area.emptySince = nil
    if not engine.isOn() then
        if person.group then
            removeGroup(area, person.group, 'fade')
        else
            removePerson(npc, area, person, 'fade')
        end

        return nil
    end

    nav.watch(npc)
    return area
end

-----------------------------------
-- Adventurers (the ported crowd)
-----------------------------------
local function crowdCount(town, h)
    for _, band in ipairs(town.crowd or {}) do
        if h >= band.from and h < band.to then
            return band.count
        end
    end

    return 0
end

-- how many adventurers now: the plan's count, within what the townspeople leave of the cap
local function adventurerTarget(area, h)
    local town = data.towns[area.zoneId]
    if not town then
        return 0
    end

    local folk     = area.count - area.advCount
    local reserved = math.max(area.folkWanted - folk, 0)
    return math.max(0, math.min(crowdCount(town, h), engine.HARD_CAP - folk - reserved))
end

engine.adventurerTarget = adventurerTarget

local function settleAt(npc, person, spot)
    person.state = spot and spot.kind or 'idle'
    if person.state == 'rest' then
        npc:setAnimation(math.randomFloat(0, 1) < 0.6 and xi.animation.HEALING or xi.animation.SIT)
    else
        npc:setAnimation(xi.animation.NONE)
    end

    if spot and (person.state == 'ah' or person.state == 'rest') then
        npc:setRotation(spot.rot)
    end
end

local function startWalk(npc, person, area)
    local targets = freeSpots(area)
    if #targets == 0 then
        return false
    end

    local pos  = npc:getPos()
    local near = {}
    for _, s in ipairs(targets) do
        if dist2(pos.x, pos.z, s.x, s.z) <= engine.WALK_RANGE * engine.WALK_RANGE then
            table.insert(near, s)
        end
    end

    if #near > 0 and math.randomFloat(0, 1) < 0.85 then
        targets = near
    end

    local target = targets[math.random(1, #targets)]
    npc:setAnimation(xi.animation.NONE)
    if not goTo(npc, person, target.x, target.y, target.z) then
        return false
    end

    takeSpot(person, target)
    person.state = 'walk'
    person.met   = nil
    return true
end

-- leaving: through a zone line or Mog House door close by, or a walk to a Home Point to warp
local function startLeaving(npc, person, area)
    local pos  = npc:getPos()
    local roll = math.randomFloat(0, 1)
    local target, how
    if roll < 0.60 then
        local near = {}
        for _, list in ipairs({ area.gates.exits, area.gates.doors }) do
            for _, g in ipairs(list) do
                if dist2(pos.x, pos.z, g.x, g.z) <= engine.LEAVE_RANGE * engine.LEAVE_RANGE then
                    table.insert(near, g)
                end
            end
        end

        if #near > 0 then
            target, how = near[math.random(1, #near)], 'gate'
        end
    elseif roll < 0.85 then
        local near = {}
        for _, s in ipairs(freeSpots(area, 'rest')) do
            if dist2(pos.x, pos.z, s.x, s.z) <= engine.WALK_RANGE * engine.WALK_RANGE then
                table.insert(near, s)
            end
        end

        if #near > 0 then
            target, how = near[math.random(1, #near)], 'warp'
        end
    end

    if not target then
        return false
    end

    npc:setAnimation(xi.animation.NONE)
    if not goTo(npc, person, target.x, target.y, target.z) then
        return false
    end

    takeSpot(person, how == 'warp' and target or nil)
    person.state   = 'leaving'
    person.leaveHow = how
    person.met     = true
    return true
end

-- two walking past each other stop, turn to each other and greet, then carry on
local function tryMeet(npc, person, area)
    local pos = npc:getPos()
    for id, other in pairs(area.members) do
        if
            other ~= person and
            other.kind == 'adventurer' and
            other.state == 'walk' and
            not other.met and
            not other.gone
        then
            local otherNpc = GetNPCByID(id)
            local op       = otherNpc and otherNpc:getPos()
            if op then
                local d = dist2(pos.x, pos.z, op.x, op.z)
                if d >= 4 and d <= 25 and math.abs((pos.y or 0) - (op.y or 0)) <= 3 then
                    local untilT = GetSystemTime() + math.random(5, 9)
                    npc:clearPath()
                    otherNpc:clearPath()
                    npc:lookAt(op)
                    otherNpc:lookAt(pos)
                    person.state, person.meetUntil, person.met = 'meet', untilT, true
                    other.state, other.meetUntil, other.met    = 'meet', untilT, true
                    npc:sendEmote(otherNpc, xi.emote.WAVE, xi.emoteMode.MOTION, false)
                    return true
                end
            end
        end
    end

    return false
end

local idleEmotes = { 'WAVE', 'LAUGH', 'THINK', 'YES', 'NO', 'BOW', 'CHEER', 'CLAP', 'SMILE', 'DOUBT', 'HUH', 'SIGH', 'GRIN', 'JOY' }

local function randomEmote(list)
    local e = xi.emote[list[math.random(1, #list)]]
    return e or xi.emote.WAVE
end

local spawnAdventurer -- forward

local function thinkAdventurer(npc, person)
    local area = prelude(npc, person)
    if not area then
        return
    end

    local zoneId = area.zoneId
    local h      = VanadielHour() + VanadielMinute() / 60

    -- someone new arrives when someone leaves
    local function replace()
        local zone = GetZone(zoneId)
        local now  = areas[zoneId]
        if
            zone and
            now and
            now.advCount < adventurerTarget(now, VanadielHour() + VanadielMinute() / 60)
        then
            spawnAdventurer(zone, now, 'arrive')
        end
    end

    if person.state == 'leaving' then
        local there = reached(npc, person.goal, engine.GATE_REACHED)
        if
            not there and
            npc:isFollowingPath() and
            GetSystemTime() - person.walkStarted < engine.GIVE_UP and
            not walkStuck(npc, person)
        then
            schedule(npc, person, engine.WALK_CHECK)
            return
        end

        npc:clearPath()
        if there and person.leaveHow == 'gate' then
            removePerson(npc, area, person, 'door', replace)
        elseif there then
            person.state = 'warping' -- a moment standing still at the crystal reads as casting the warp
            schedule(npc, person, math.random(3000, 5000))
        else
            removePerson(npc, area, person, 'fade', replace)
        end

        return
    end

    if person.state == 'warping' then
        removePerson(npc, area, person, 'fade', replace)
        return
    end

    -- more than wanted (night, or room made for the townspeople): this one leaves, unless enough of the
    -- others are already on their way out
    local staying = 0
    for _, other in pairs(area.members) do
        if
            other.kind == 'adventurer' and
            other.state ~= 'leaving' and
            other.state ~= 'warping'
        then
            staying = staying + 1
        end
    end

    if staying > adventurerTarget(area, h) then
        if not startLeaving(npc, person, area) then
            removePerson(npc, area, person, 'fade')
            return
        end

        schedule(npc, person, engine.WALK_CHECK)
        return
    end

    if person.state == 'meet' then
        if GetSystemTime() < (person.meetUntil or 0) then
            schedule(npc, person, engine.WALK_CHECK)
            return
        end

        if
            person.spot and
            goTo(npc, person, person.spot.x, person.spot.y, person.spot.z)
        then
            person.state = 'walk'
            schedule(npc, person, engine.WALK_CHECK)
        else
            settleAt(npc, person, nil)
            schedule(npc, person)
        end

        return
    end

    if person.state == 'walk' then
        if
            npc:isFollowingPath() and
            GetSystemTime() - person.walkStarted < engine.WALK_GIVE_UP
        then
            if walkStuck(npc, person) then
                npc:clearPath()
            else
                if not person.met and math.randomFloat(0, 1) < 0.12 then
                    tryMeet(npc, person, area)
                end

                schedule(npc, person, engine.WALK_CHECK)
                return
            end
        end

        local pos = npc:getPos()
        person.x, person.z = pos.x, pos.z
        if person.spot and dist2(pos.x, pos.z, person.spot.x, person.spot.z) > 16 then
            takeSpot(person, nil) -- did not get there: it stands where it is
            settleAt(npc, person, nil)
        else
            settleAt(npc, person, person.spot)
        end

        schedule(npc, person)
        return
    end

    -- now and then someone logs out or zones away, and someone new comes in
    if math.randomFloat(0, 1) < 0.012 then
        if startLeaving(npc, person, area) then
            schedule(npc, person, engine.WALK_CHECK)
            return
        end

        removePerson(npc, area, person, 'fade', replace)
        return
    end

    -- someone close: look at them, sometimes wave (a motion, no chat line)
    for _, player in ipairs(npc:getZone():getPlayers()) do
        local p = player:getPos()
        if
            person.x and
            dist2(p.x, p.z, person.x, person.z) <= engine.NEAR_PLAYER * engine.NEAR_PLAYER and
            math.randomFloat(0, 1) < 0.25
        then
            if person.state ~= 'rest' then
                npc:lookAt(p)
            end

            if math.randomFloat(0, 1) < 0.3 then
                npc:sendEmote(player, xi.emote.WAVE, xi.emoteMode.MOTION, false)
            end

            schedule(npc, person)
            return
        end
    end

    local roll = math.randomFloat(0, 1)
    if person.state == 'rest' then
        if roll < 0.06 and startWalk(npc, person, area) then
            schedule(npc, person, engine.WALK_CHECK)
            return
        elseif roll < 0.12 then
            npc:setAnimation(npc:getAnimation() == xi.animation.SIT and xi.animation.HEALING or xi.animation.SIT)
        end
    elseif person.state == 'ah' then
        if roll < 0.10 and startWalk(npc, person, area) then
            schedule(npc, person, engine.WALK_CHECK)
            return
        elseif roll < 0.20 then
            npc:sendEmote(npc, xi.emote.THINK, xi.emoteMode.MOTION, false)
        elseif roll < 0.35 and person.spot then
            npc:setRotation((person.spot.rot + math.random(-20, 20)) % 256)
        end
    else
        if roll < 0.18 and startWalk(npc, person, area) then
            schedule(npc, person, engine.WALK_CHECK)
            return
        elseif roll < 0.45 then
            npc:sendEmote(npc, randomEmote(idleEmotes), xi.emoteMode.MOTION, false)
        elseif roll < 0.60 then
            npc:setRotation(math.random(0, 255))
        end
    end

    schedule(npc, person)
end

-- how: 'start' (on a spot of its kind) or 'arrive' (through a zone line, out of the Mog House, or by a Home Point)
spawnAdventurer = function(zone, area, how)
    local town = data.towns[area.zoneId]
    if
        not town or
        area.advCount >= adventurerTarget(area, VanadielHour() + VanadielMinute() / 60)
    then
        return nil
    end

    local kindWanted = how == 'arrive' and 'rest' or pickWeighted({ rest = 25, ah = 20, idle = 30, walk = 25 })
    local spots = freeSpots(area, kindWanted ~= 'walk' and kindWanted or nil)
    if #spots == 0 then
        spots = freeSpots(area)
    end

    if #spots == 0 then
        return nil
    end

    local spot = spots[math.random(1, #spots)]
    local gate = nil
    if how == 'arrive' and math.randomFloat(0, 1) < 0.6 then
        local list = {}
        for _, g in ipairs(area.gates.exits) do
            table.insert(list, g)
        end

        for _, g in ipairs(area.gates.doors) do
            table.insert(list, g)
        end

        if #list > 0 then
            gate = list[math.random(1, #list)]
        end
    end

    local at      = gate or spot
    local race    = pickWeighted(adventurerRaces)
    local bracket = pickWeighted(town.levels or { [10] = 1 })
    local name    = makeName(race, area.usedNames, drawFor(nil))

    -- the look: an outfit of a job at this level (the extra jobs from level 30), a face of 0 to 15
    local job = extraJobs[math.random(1, #extraJobs)]
    if bracket < 30 or math.randomFloat(0, 1) < 0.35 then
        job = baseJobs[math.random(1, #baseJobs)]
    end

    local outfits = (data.looks.outfits[job] or {})[bracket]
    local gear    = string.rep('0', 32)
    if outfits and #outfits > 0 then
        gear = outfits[math.random(1, #outfits)]
    end

    local npc, person = spawnPerson(zone, area, {
        kind  = 'adventurer',
        name  = name,
        look  = string.format('0x0100%02X%02X%s', math.random(0, 15), race, gear),
        x     = at.x,
        y     = at.y,
        z     = at.z,
        rot   = at.rot,
    })
    if not npc then
        if name then
            area.usedNames[name] = nil
        end

        return nil
    end

    takeSpot(person, (not gate) and spot or nil)
    if how == 'arrive' then
        if not gate then
            npc:entityAnimationPacket(xi.animationString.STATUS_VISIBLE)
        end

        person.state = 'idle'
        npc:timer(gate and math.random(1000, 2500) or math.random(2000, 4000), function(n)
            if not person.gone then
                startWalk(n, person, area)
                schedule(n, person, engine.WALK_CHECK)
            end
        end)
    elseif kindWanted == 'walk' then
        settleAt(npc, person, spot)
        npc:timer(math.random(1000, 6000), function(n)
            if not person.gone then
                startWalk(n, person, area)
                schedule(n, person, engine.WALK_CHECK)
            end
        end)
    else
        settleAt(npc, person, spot)
        schedule(npc, person, math.random(2000, engine.THINK_MAX))
    end

    return npc
end

-----------------------------------
-- Families
-----------------------------------
-- where each one walks, relative to the leader: { to the right, behind }
local familySlots =
{
    { 1.3, 0.3 },   -- the second adult, beside
    { -1.1, 1.6 },  -- children behind
    { 1.1, 1.9 },
    { 0.0, 2.8 },
}

local function slotSpot(lead, heading, slot)
    local fx, fz = math.cos(heading), -math.sin(heading)
    local rx, rz = -fz, fx
    return { x = lead.x + rx * slot[1] - fx * slot[2], y = lead.y, z = lead.z + rz * slot[1] - fz * slot[2] }
end

-- the family's members (but the leader) walk to their places around the leader, hurrying when behind;
-- returns how far the furthest one is behind: its distance from the leader beyond its place's distance
-- (measured to the leader, not to the place, which may be behind a wall and so out of reach), and the
-- ones further behind than LAG_WAIT with their places: { npc, person, want }
local function followLeader(area, group, leadNpc)
    local lead = leadNpc:getPos()
    local last = group.lastLead
    if last and dist2(lead.x, lead.z, last.x, last.z) > 0.09 then
        group.heading = math.atan2(-(lead.z - last.z), lead.x - last.x)
    end

    -- standing: the heading of its last walk, so nobody changes sides when the family stops
    local heading = group.heading or (lead.rot or 0) / 256 * 2 * math.pi

    group.lastLead = { x = lead.x, z = lead.z }
    local speed    = data.towns[area.zoneId].speed
    local worst    = 0
    local behind   = {}
    for i, person in ipairs(group.members) do
        if i > 1 and not person.gone then
            local npc = GetNPCByID(person.id)
            if npc then
                nav.watch(npc)
                local slot = familySlots[i - 1] or familySlots[#familySlots]
                local want = slotSpot(lead, heading, slot)
                local pos  = npc:getPos()
                local d    = math.sqrt(dist2(pos.x, pos.z, want.x, want.z))
                local lag  = math.sqrt(dist2(pos.x, pos.z, lead.x, lead.z)) - math.sqrt(slot[1] * slot[1] + slot[2] * slot[2])
                worst = math.max(worst, lag)
                if lag > engine.LAG_WAIT then
                    table.insert(behind, { npc = npc, person = person, want = want })
                end

                if d > 1.0 then
                    local hurry = d > 3 and speed.hurry or speed.walk
                    if person.speed ~= hurry then
                        npc:setBaseSpeed(hurry)
                        person.speed = hurry
                    end

                    goTo(npc, person, want.x, want.y, want.z, lead)
                elseif group.state == 'pause' and not person.faced then
                    npc:lookAt(lead)
                    person.faced = true
                end

                if d > 1.0 then
                    person.faced = nil
                end
            end
        end
    end

    return worst, behind
end

local function strollTarget(area, group, from)
    local options = {}
    for _, s in ipairs(area.spots) do
        if
            s.kind == 'idle' and
            dist2(from.x, from.z, s.x, s.z) <= engine.FAMILY_RANGE * engine.FAMILY_RANGE and
            dist2(from.x, from.z, s.x, s.z) > 64
        then
            table.insert(options, s)
        end
    end

    for index, pa in ipairs(data.towns[area.zoneId].play or {}) do
        local centre = playCentre(area, index, pa)
        if
            centre and
            dist2(from.x, from.z, centre.x, centre.z) <= engine.FAMILY_RANGE * engine.FAMILY_RANGE
        then
            table.insert(options, centre)
        end
    end

    if #options == 0 then
        return nil
    end

    return options[math.random(1, #options)]
end

local function sendFamilyHome(area, group, leadNpc)
    local pos  = leadNpc:getPos()
    local door = nearest(area.gates.doors, pos.x, pos.z) or nearest(area.gates.exits, pos.x, pos.z)
    group.state = 'home'
    group.waiting = nil
    group.homeSince = GetSystemTime()
    if door and goTo(leadNpc, group.members[1], door.x, door.y, door.z) then
        group.target = door
    else
        group.target = nil
    end
end

engine.sendFamilyHome = sendFamilyHome

local function thinkFamily(npc, person)
    local area = prelude(npc, person)
    if not area then
        return
    end

    local group = person.group
    local h     = VanadielHour() + VanadielMinute() / 60
    local pos   = npc:getPos()
    person.x, person.z = pos.x, pos.z

    local window = group.window
    if group.state ~= 'home' and not (h >= window.from and h < window.to) then
        sendFamilyHome(area, group, npc)
    end

    local worst, behind = followLeader(area, group, npc)

    if group.state == 'home' then
        if group.target == nil then
            removeGroup(area, group, 'fade')
            return
        end

        -- the leader goes in; each of the others goes in when it reaches the door itself
        if reached(npc, group.target, engine.GATE_REACHED) then
            local door = group.target
            for i, member in ipairs(group.members) do
                local memberNpc = i > 1 and not member.gone and GetNPCByID(member.id)
                if memberNpc then
                    member.state     = 'toDoor'
                    member.door      = door
                    member.doorSince = GetSystemTime()
                    goTo(memberNpc, member, door.x, door.y, door.z)
                    schedule(memberNpc, member, engine.WALK_CHECK)
                end
            end

            removePerson(npc, area, person, 'door')
            leaveGroup(area, person)
            return
        end

        if GetSystemTime() - group.homeSince >= engine.GIVE_UP then
            removeGroup(area, group, 'fade')
            return
        end
    end

    if group.state == 'walk' or group.state == 'home' then
        -- the leader waits for anyone left behind, then walks on; after WAIT_LIMIT anyone still behind
        -- (caught on something) is put at its place beside the leader
        if worst > engine.LAG_WAIT and not group.waiting then
            npc:clearPath()
            group.waiting   = true
            group.waitSince = GetSystemTime()
        elseif group.waiting and GetSystemTime() - group.waitSince >= engine.WAIT_LIMIT then
            for _, late in ipairs(behind) do
                local x, y, z = nav.snap(late.npc, late.want, pos, 'anchor')
                late.npc:clearPath()
                late.npc:setPos(x, y, z, pos.rot or 0)
            end

            group.waiting = nil
            goTo(npc, person, group.target.x, group.target.y, group.target.z)
        elseif group.waiting and worst <= engine.LAG_WAIT / 2 then
            group.waiting = nil
            goTo(npc, person, group.target.x, group.target.y, group.target.z)
        elseif
            group.state == 'walk' and
            not group.waiting and
            (
                reached(npc, group.target, 2.5) or
                not npc:isFollowingPath() or
                GetSystemTime() - person.walkStarted >= engine.WALK_GIVE_UP
            )
        then
            group.state = 'pause'
            group.pauseUntil = GetSystemTime() + math.random(10, 25)
        end
    elseif group.state == 'pause' then
        if GetSystemTime() >= group.pauseUntil then
            local target = strollTarget(area, group, pos)
            if target and goTo(npc, person, target.x, target.y, target.z) then
                group.state  = 'walk'
                group.target = target
            else
                group.pauseUntil = GetSystemTime() + math.random(10, 25)
            end
        elseif math.randomFloat(0, 1) < 0.15 then
            local child = group.members[math.random(2, math.max(2, #group.members))]
            local childNpc = child and not child.gone and child.kind == 'child' and GetNPCByID(child.id)
            if childNpc then
                childNpc:sendEmote(npc, randomEmote({ 'JOY', 'POINT', 'CHEER', 'LAUGH' }), xi.emoteMode.MOTION, false)
            end
        end
    end

    schedule(npc, person, engine.GROUP_CHECK)
end

-- one of a family on its way in after the leader: in at the door, or a fade after DOOR_WAIT
local function thinkToDoor(npc, person)
    local area = prelude(npc, person)
    if not area then
        return
    end

    if reached(npc, person.door, engine.GATE_REACHED) then
        removePerson(npc, area, person, 'door')
        leaveGroup(area, person)
        return
    end

    if GetSystemTime() - person.doorSince >= engine.DOOR_WAIT then
        removePerson(npc, area, person, 'fade')
        leaveGroup(area, person)
        return
    end

    if not npc:isFollowingPath() then
        goTo(npc, person, person.door.x, person.door.y, person.door.z)
    end

    schedule(npc, person, engine.WALK_CHECK)
end

-- a partner of the other sex: of the same race, or a Hume for a Mithra (all women) or a Galka (all men)
local partnerRace =
{
    [xi.race.HUME_M]   = xi.race.HUME_F,
    [xi.race.HUME_F]   = xi.race.HUME_M,
    [xi.race.ELVAAN_M] = xi.race.ELVAAN_F,
    [xi.race.ELVAAN_F] = xi.race.ELVAAN_M,
    [xi.race.TARU_M]   = xi.race.TARU_F,
    [xi.race.TARU_F]   = xi.race.TARU_M,
    [xi.race.MITHRA]   = xi.race.HUME_M,
    [xi.race.GALKA]    = xi.race.HUME_F,
}

local function spawnFamily(zone, area, index, plan, h)
    local town   = data.towns[area.zoneId]
    local adults = math.random(1, 2)
    local kids   = math.random(1, 3)
    if area.count + adults + kids > engine.HARD_CAP then
        return nil
    end

    -- just out of the Mog House in its first hour, else already out in town
    local start
    if h < plan.from + 1 then
        start = nearest(area.gates.doors, 0, 0)
    end

    if not start then
        local idle = freeSpots(area, 'idle')
        start = #idle > 0 and idle[math.random(1, #idle)] or nil
    end

    if not start then
        return nil
    end

    local race  = pickWeighted(town.folk)
    local group = { plan = 'family', index = index, window = plan, members = {}, state = 'pause', pauseUntil = GetSystemTime() + math.random(2, 4) }
    local races = { race }
    if adults == 2 then
        table.insert(races, partnerRace[race] or race)
    end

    for _ = 1, kids do
        table.insert(races, childRaceFor(race))
    end

    local heading = (start.rot or 0) / 256 * 2 * math.pi
    for i, r in ipairs(races) do
        local isChild = i > adults
        local at      = start
        if i > 1 then
            local want = slotSpot(start, heading, familySlots[i - 1] or familySlots[#familySlots])
            local x, y, z = nav.snap(zone, want, start, 'anchor')
            at = { x = x, y = y, z = z }
        end

        local name = makeName(r, area.usedNames, drawFor(nil))
        local npc, person = spawnPerson(zone, area, {
            kind  = isChild and 'child' or 'adult',
            name  = name,
            look  = isChild and childLook(r) or citizenLook(r, drawFor(nil)),
            x     = at.x,
            y     = at.y,
            z     = at.z,
            rot   = start.rot,
            speed = town.speed.walk,
            group = group,
            state = 'family',
        })
        if npc then
            person.speed = town.speed.walk
            table.insert(group.members, person)
            if i == 1 then
                group.leader = person
                schedule(npc, person, math.random(1000, 3000))
            end
        elseif name then
            area.usedNames[name] = nil
        end

        if i == 1 and not npc then
            return nil
        end
    end

    area.families[index] = group
    return group
end

-----------------------------------
-- Children at play
-----------------------------------
local playEmotes = { 'JOY', 'CHEER', 'LAUGH', 'CLAP', 'HURRAY', 'POINT', 'WAVE' }

local function playPoint(zone, pa)
    for _ = 1, 6 do
        local a = math.randomFloat(0, 2 * math.pi)
        local r = math.randomFloat(0, pa.radius)
        local x, y, z, how = nav.snap(zone, { x = pa.x + r * math.cos(a), y = pa.y, z = pa.z + r * math.sin(a) }, pa, 'anchor')
        if how ~= 'failed' and how ~= 'anchor' then
            return { x = x, y = y, z = z }
        end
    end

    return { x = pa.x, y = pa.y, z = pa.z }
end

local function thinkPlay(npc, person)
    local area = prelude(npc, person)
    if not area then
        return
    end

    local group = person.group
    local pa    = group.window
    local zone  = npc:getZone()
    local pos   = npc:getPos()
    local town  = data.towns[area.zoneId]

    local h = VanadielHour() + VanadielMinute() / 60
    if person.state ~= 'home' and not (h >= pa.from and h < pa.to) then
        person.state = 'home'
        local door = nearest(area.gates.doors, pos.x, pos.z) or nearest(area.gates.exits, pos.x, pos.z)
        npc:setBaseSpeed(town.speed.hurry)
        if not door or not goTo(npc, person, door.x, door.y, door.z) then
            removePerson(npc, area, person, 'fade')
            leaveGroup(area, person)
            return
        end

        person.homeDoor = door
        schedule(npc, person, engine.WALK_CHECK)
        return
    end

    if person.state == 'home' then
        if reached(npc, person.homeDoor, engine.GATE_REACHED) then
            removePerson(npc, area, person, 'door')
            leaveGroup(area, person)
        elseif
            not npc:isFollowingPath() or
            GetSystemTime() - person.walkStarted >= engine.GIVE_UP
        then
            removePerson(npc, area, person, 'fade')
            leaveGroup(area, person)
        else
            schedule(npc, person, engine.WALK_CHECK)
        end

        return
    end

    -- on the way to the play area: run there first
    if person.state == 'arrive' then
        if
            npc:isFollowingPath() and
            not reached(npc, pa, pa.radius) and
            GetSystemTime() - person.walkStarted < engine.GIVE_UP
        then
            schedule(npc, person, engine.WALK_CHECK)
            return
        end

        person.state = 'play'
    end

    local roll = math.randomFloat(0, 1)
    if dist2(pos.x, pos.z, pa.x, pa.z) > (pa.radius + 3) * (pa.radius + 3) then
        goTo(npc, person, pa.x, pa.y, pa.z)
    elseif roll < 0.5 then
        local p = playPoint(zone, pa)
        goTo(npc, person, p.x, p.y, p.z, pa)
    elseif roll < 0.7 then
        -- chase another child of the area
        local others = {}
        for _, other in ipairs(group.members) do
            if other ~= person and not other.gone then
                table.insert(others, other)
            end
        end

        local other = #others > 0 and others[math.random(1, #others)] or nil
        local otherNpc = other and GetNPCByID(other.id)
        if otherNpc then
            local op = otherNpc:getPos()
            if dist2(op.x, op.z, pa.x, pa.z) <= pa.radius * pa.radius then
                goTo(npc, person, op.x, op.y, op.z, pa)
            end
        end
    elseif roll < 0.85 then
        npc:clearPath()
        npc:sendEmote(npc, randomEmote(playEmotes), xi.emoteMode.MOTION, false)
    else
        npc:setRotation(math.random(0, 255))
    end

    schedule(npc, person, math.random(engine.PLAY_MIN, engine.PLAY_MAX))
end

local function spawnChild(zone, area, index, pa, h, group)
    local town = data.towns[area.zoneId]
    local race = childRaceFor(pickWeighted(town.folk))
    local fromHome = h < pa.from + 1 and nearest(area.gates.doors, pa.x, pa.z) or nil
    local at = fromHome or playPoint(zone, pa)
    local name = makeName(race, area.usedNames, drawFor(nil))
    local npc, person = spawnPerson(zone, area, {
        kind  = 'child',
        name  = name,
        look  = childLook(race),
        x     = at.x,
        y     = at.y,
        z     = at.z,
        rot   = math.random(0, 255),
        speed = town.speed.play,
        group = group,
        state = fromHome and 'arrive' or 'play',
    })
    if not npc then
        if name then
            area.usedNames[name] = nil
        end

        return nil
    end

    table.insert(group.members, person)
    if fromHome then
        goTo(npc, person, pa.x, pa.y, pa.z)
    end

    schedule(npc, person, math.random(1000, 3000))
    return person
end

-----------------------------------
-- Roles: people who go to work, also into another area
-----------------------------------
-- Where a role is at hour h, seen from zoneId: nil, or { name, spawn = 'door' | 'gate' | 'work', exit = 'gate' | 'door' }
local function rolePhase(role, h, zoneId)
    if role.home == role.work then
        if zoneId == role.work and h >= role.from - 0.5 and h < role.to then
            return { name = 'work', spawn = h < role.from and 'door' or 'work', exit = 'door' }
        end

        return nil
    end

    if zoneId == role.home and h >= role.from - 1 and h < role.from - 0.5 then
        return { name = 'leave home', spawn = 'door', exit = 'gate', toZone = role.work, walkOnly = true }
    end

    if zoneId == role.work and h >= role.from - 0.5 and h < role.to then
        return { name = 'work', spawn = h < role.from and 'gate' or 'work', exit = 'gate', fromZone = role.home, toZone = role.home }
    end

    if zoneId == role.home and h >= role.to + 0.5 and h < role.to + 1 then
        return { name = 'come home', spawn = 'gate', exit = 'door', fromZone = role.work, walkOnly = true }
    end

    return nil
end

engine.rolePhase = rolePhase

local function startRoleExit(npc, person, area)
    local phase = person.phase
    local pos   = npc:getPos()
    local exit
    if phase.exit == 'gate' then
        exit = exitTowards(area, phase.toZone)
    end

    exit = exit or (nearest(area.gates.doors, pos.x, pos.z) or nearest(area.gates.exits, pos.x, pos.z))
    person.state = 'leaving'
    person.exit  = exit
    if not exit or not goTo(npc, person, exit.x, exit.y, exit.z) then
        area.roleDone[person.role.key] = phase.name
        removePerson(npc, area, person, 'fade')
        return false
    end

    return true
end

local function thinkWorker(npc, person)
    local area = prelude(npc, person)
    if not area then
        return
    end

    local role  = person.role
    local phase = rolePhase(role, VanadielHour() + VanadielMinute() / 60, area.zoneId)

    if person.state == 'leaving' then
        if reached(npc, person.exit, engine.GATE_REACHED) then
            area.roleDone[role.key] = person.phase.name
            removePerson(npc, area, person, 'door')
        elseif
            not npc:isFollowingPath() or
            GetSystemTime() - person.walkStarted >= engine.GIVE_UP
        then
            area.roleDone[role.key] = person.phase.name
            removePerson(npc, area, person, 'fade')
        else
            schedule(npc, person, engine.WALK_CHECK)
        end

        return
    end

    -- its time here is over (or it only walks through): out it goes
    if phase == nil or phase.name ~= person.phase.name or person.phase.walkOnly then
        if startRoleExit(npc, person, area) then
            schedule(npc, person, engine.WALK_CHECK)
        end

        return
    end

    local place = data.towns[area.zoneId].places[role.place]
    if person.state == 'toWork' then
        if
            npc:isFollowingPath() and
            not reached(npc, place, 1.5) and
            GetSystemTime() - person.walkStarted < engine.GIVE_UP
        then
            schedule(npc, person, engine.WALK_CHECK)
            return
        end

        person.state = 'work'
        npc:setRotation(place.rot)
    end

    local roll = math.randomFloat(0, 1)
    if roll < 0.15 then
        npc:sendEmote(npc, randomEmote({ 'THINK', 'YES', 'POINT', 'SIGH' }), xi.emoteMode.MOTION, false)
    elseif roll < 0.35 then
        npc:setRotation((place.rot + math.random(-24, 24)) % 256)
    elseif roll < 0.45 then
        npc:setRotation(place.rot)
    end

    schedule(npc, person)
end

local function spawnWorker(zone, area, role, phase)
    local town = data.towns[area.zoneId]
    local at
    if phase.spawn == 'door' then
        local place = town.places[role.place]
        at = place and nearest(area.gates.doors, place.x, place.z) or nearest(area.gates.doors, 0, 0)
    elseif phase.spawn == 'gate' then
        at = exitTowards(area, phase.fromZone)
    else
        at = town.places[role.place]
    end

    if not at then
        area.roleDone[role.key] = phase.name
        return nil
    end

    local name, look = roleIdentity(role)
    local npc, person = spawnPerson(zone, area, {
        kind  = 'worker',
        name  = name,
        look  = look,
        x     = at.x,
        y     = at.y,
        z     = at.z,
        rot   = at.rot,
        speed = town.speed.walk,
        role  = role,
        state = 'toWork',
    })
    if not npc then
        return nil
    end

    person.phase = phase
    area.roles[role.key] = person
    if phase.walkOnly then
        -- false: no way out from here, and it has been removed again
        if not startRoleExit(npc, person, area) then
            return nil
        end
    elseif phase.spawn == 'work' then
        person.state = 'work'
    else
        local place = town.places[role.place]
        goTo(npc, person, place.x, place.y, place.z)
    end

    schedule(npc, person, phase.spawn == 'work' and math.random(2000, engine.THINK_MAX) or engine.WALK_CHECK)
    return person
end

-----------------------------------
-- Think: one entry for every timer
-----------------------------------
think = function(npc, person)
    if person.kind == 'adventurer' then
        thinkAdventurer(npc, person)
    elseif person.kind == 'worker' then
        thinkWorker(npc, person)
    elseif person.state == 'toDoor' then
        thinkToDoor(npc, person)
    elseif person.group and person.group.plan == 'play' then
        thinkPlay(npc, person)
    elseif person.group and person.group.leader == person then
        thinkFamily(npc, person)
    end
end

-----------------------------------
-- The plan of an area: who should be out now. Run every TICK_MS while a player is in the area.
-----------------------------------
engine.tick = function(zone, force)
    if not zone or not engine.isOn() then
        return 0
    end

    local zoneId = zone:getID()
    local town   = data.towns[zoneId]
    if not town then
        return 0
    end

    local area = areaOf(zoneId)
    local now  = GetSystemTime()
    if
        not force and
        area.lastTick and
        now - area.lastTick < engine.TICK_MS / 1000 - 1
    then
        return 0
    end

    area.lastTick   = now
    area.emptySince = nil

    -- the obstacles of now (a failed bake of them is tried again), and the area moved onto a new navmesh
    setBlockers(zone, zoneId)
    local generation = zone:getNavmeshGeneration()
    if area.navGen ~= generation then
        moveToNavmesh(area, generation)
    end

    local h      = VanadielHour() + VanadielMinute() / 60
    local made   = 0
    local wanted = 0

    -- families
    for index, plan in ipairs(town.families or {}) do
        local group = area.families[index]
        if h >= plan.from and h < plan.to then
            if group == nil then
                group = spawnFamily(zone, area, index, plan, h)
                made = made + (group and #group.members or 0)
            end

            wanted = wanted + (group and #group.members or 3)
        elseif
            group and
            group.state ~= 'home' and
            group.leader and
            not group.leader.gone
        then
            local leadNpc = GetNPCByID(group.leader.id)
            if leadNpc then
                sendFamilyHome(area, group, leadNpc)
            end
        end
    end

    -- children at play (each child goes home by itself at the end of its area's hours)
    for index, pa in ipairs(town.play or {}) do
        if h >= pa.from and h < pa.to then
            local centre = playCentre(area, index, pa)
            local group  = area.play[index]
            if group == nil and centre then
                group = { plan = 'play', index = index, window = centre, members = {} }
                area.play[index] = group
            end

            if group then
                local present = 0
                for _, person in ipairs(group.members) do
                    if not person.gone then
                        present = present + 1
                    end
                end

                for _ = present + 1, pa.count do
                    if spawnChild(zone, area, index, centre, h, group) then
                        made = made + 1
                    end
                end

                wanted = wanted + pa.count
            end
        end
    end

    -- roles
    for _, role in ipairs(data.towns.roles or {}) do
        local phase = rolePhase(role, h, zoneId)
        if phase == nil then
            area.roleDone[role.key] = nil
        elseif area.roleDone[role.key] ~= phase.name then
            wanted = wanted + 1
            if area.roles[role.key] == nil and spawnWorker(zone, area, role, phase) then
                made = made + 1
            end
        end
    end

    area.folkWanted = wanted

    -- adventurers: filled the first time, then one arrival per plan
    local target = adventurerTarget(area, h)
    if not area.filled then
        local tries = 0
        while area.advCount < target and tries < engine.HARD_CAP * 2 do
            tries = tries + 1
            if spawnAdventurer(zone, area, 'start') then
                made = made + 1
            elseif #freeSpots(area) == 0 then
                break
            end
        end

        area.filled = true
    elseif area.advCount < target and spawnAdventurer(zone, area, 'arrive') then
        made = made + 1
    end

    return made
end

-- A player came into an area: its plan now, and every TICK_MS while that player stays.
engine.onPlayerIn = function(player)
    local here = player:getZoneID()
    if not engine.isOn() or not engine.hasTown(here) then
        return
    end

    -- one tick loop per player: a newer arrival ends the older loop. Kept here, not in a local
    -- variable of the player, which the server clears on zoning (an old loop would match again).
    local id    = player:getID()
    local token = (tickTokens[id] or 0) + 1
    tickTokens[id] = token
    local function tick(p)
        if tickTokens[id] ~= token or p:getZoneID() ~= here then
            return
        end

        engine.tick(p:getZone())
        p:timer(engine.TICK_MS, tick)
    end

    -- a moment after arriving, so the area has finished loading for the client
    player:timer(3000, tick)
end

engine.status = function(zoneId)
    local area = areas[zoneId]
    if not area then
        return string.format('%s; nobody out in this area', engine.isOn() and 'on' or 'off')
    end

    local kinds = {}
    for _, person in pairs(area.members) do
        kinds[person.kind] = (kinds[person.kind] or 0) + 1
    end

    return string.format('%s; Vana\'diel hour %d; %d people (adventurers %d, adults %d, children %d, workers %d), %d spots',
        engine.isOn() and 'on' or 'off', VanadielHour(), area.count, kinds.adventurer or 0, kinds.adult or 0,
        kinds.child or 0, kinds.worker or 0, #area.spots)
end

return engine

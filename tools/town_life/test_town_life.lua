-----------------------------------
-- Town life tests, without the map server or the database.
--
-- Run from the repository root:
--   luajit tools/town_life/test_town_life.lua
--
-- Loads the real modules/local/lua/town_life.lua and town_life/*.lua with stand-ins for the core:
-- zones with players, server-made NPCs whose timers fire and who walk to their goal at their speed,
-- a Vana'diel clock (one Vana'diel minute is 2.4 real seconds) and a navmesh stand-in. Exits 1 when
-- a check fails.
-----------------------------------
local failures, passes = 0, 0

local function check(name, cond, detail)
    if cond then
        passes = passes + 1
        print(string.format('ok   %s', name))
    else
        failures = failures + 1
        print(string.format('FAIL %s%s', name, detail and string.format('  (%s)', tostring(detail)) or ''))
    end
end

-----------------------------------
-- Clock
-----------------------------------
local clock = { ms = 0, vanaBase = 0 } -- vanaBase: Vana'diel minutes at ms 0

local function vanaMinutes()
    return clock.vanaBase + clock.ms / 2400
end

local function setHour(h)
    clock.vanaBase = h * 60 - clock.ms / 2400
end

function GetSystemTime()
    return 1800000000 + math.floor(clock.ms / 1000)
end

function VanadielHour()
    return math.floor(vanaMinutes() / 60) % 24
end

function VanadielMinute()
    return math.floor(vanaMinutes()) % 60
end

math.randomFloat = function(low, high)
    return low + math.random(0, 1000000) / 1000000 * (high - low)
end

-----------------------------------
-- Core stand-ins
-----------------------------------
xi = {}
xi.settings  = { main = { TOWN_LIFE = 1 } }
xi.objType   = { PC = 1, NPC = 2 }
xi.status    = { NORMAL = 0, DISAPPEAR = 2 }
xi.animation = { NONE = 0, HEALING = 33, SIT = 47 }
xi.emoteMode = { ALL = 0, TEXT = 1, MOTION = 2 }
xi.emote     = { POINT = 0, BOW = 1, LAUGH = 4, NO = 6, YES = 7, WAVE = 8, JOY = 11, CHEER = 12, CLAP = 13, SMILE = 15, SIGH = 19, GRIN = 30, THINK = 32, DOUBT = 34, HUH = 37, HURRAY = 43 }
xi.msg       = { channel = { SYSTEM_3 = 29 } }
xi.animationString = { STATUS_VISIBLE = 'deru', STATUS_DISAPPEAR = 'kesu' }
xi.module    = {}
dofile('scripts/enum/race.lua') -- the real enum, as the module uses it
xi.player    = {}
xi.events    = { handler = {} }
xi.events.handler.checkSeasonalEvents = function()
end

local stats = {}
local function resetStats()
    stats =
    {
        inserts      = 0,
        offMeshGoals = 0,
        offMeshSpawn = 0,
        textEmotes   = 0,
        timerBeforeAi = 0,
        maxAlive     = {},
        gone         = {}, -- [entity id] = 'door' (went in or out at once) or 'fade' (the disappear effect)
        goneAt       = {}, -- [entity id] = { x, z, ms } where and when it went
        placed       = 0,  -- setPos calls (someone put somewhere without walking)
    }
end

resetStats()

local zones    = {}
local entities = {} -- [id] = live entity
local timers   = {} -- { at, entity, fn }

-- walkable: a list of rectangles { x1, z1, x2, z2 } (nil: everything); walls: rectangles that are not
local function navigable(zone, x, z)
    for _, w in ipairs(zone.walls or {}) do
        if x >= w[1] and x <= w[3] and z >= w[2] and z <= w[4] then
            return false
        end
    end

    return true
end

local entityClass = {}
entityClass.__index = entityClass

function entityClass:getID()
    return self.id
end

function entityClass:getZoneID()
    return self.zone.id
end

function entityClass:getZone()
    return self.zone
end

function entityClass:getName()
    return self.name
end

function entityClass:getPos()
    return { x = self.x, y = self.y, z = self.z, rot = self.rot }
end

function entityClass:timer(ms, fn)
    if self.isNpc and not self.ai then
        stats.timerBeforeAi = stats.timerBeforeAi + 1
    end

    table.insert(timers, { at = clock.ms + ms, entity = self, fn = fn })
end

function entityClass:getLocalVar(k)
    return self.vars[k] or 0
end

function entityClass:setLocalVar(k, v)
    self.vars[k] = v
end

function entityClass:printToPlayer(text)
    table.insert(self.said, text)
end

function entityClass:initNpcAi()
    self.ai = true
    -- the server replaces the AI and its queued timers
    for i = #timers, 1, -1 do
        if timers[i].entity == self then
            table.remove(timers, i)
        end
    end
end

function entityClass:setBaseSpeed(s)
    self.speed = s
end

function entityClass:setStatus(s)
    self.status = s
    if s == xi.status.DISAPPEAR then
        stats.gone[self.id] = self.lastAnim == xi.animationString.STATUS_DISAPPEAR and 'fade' or 'door'
        stats.goneAt[self.id] = { x = self.x, z = self.z, ms = clock.ms }
        entities[self.id] = nil
        self.zone.npcs[self.id] = nil
        self.dead = true
        for i = #timers, 1, -1 do
            if timers[i].entity == self then
                table.remove(timers, i)
            end
        end
    end
end

function entityClass:setAnimation(a)
    self.anim = a
end

function entityClass:getAnimation()
    return self.anim or 0
end

function entityClass:setRotation(r)
    assert(r >= 0 and r <= 255 and r == math.floor(r), string.format('rotation %s', tostring(r)))
    self.rot = r
end

function entityClass:lookAt(p)
    assert(type(p) == 'table' and p.x, 'lookAt wants a position')
end

function entityClass:sendEmote(target, e, mode)
    assert(target ~= nil and type(e) == 'number', 'emote')
    if mode ~= xi.emoteMode.MOTION then
        stats.textEmotes = stats.textEmotes + 1
    end
end

function entityClass:entityAnimationPacket(s)
    self.lastAnim = s
end

function entityClass:pathTo(x, y, z)
    assert(self.ai, 'pathTo before initNpcAi')
    if not navigable(self.zone, x, z) then
        stats.offMeshGoals = stats.offMeshGoals + 1
    end

    self.path = { x = x, y = y, z = z }
end

function entityClass:isFollowingPath()
    return self.path ~= nil
end

function entityClass:clearPath()
    self.path = nil
end

function entityClass:setPos(x, y, z)
    stats.placed = stats.placed + 1
    self.x, self.y, self.z = x, y, z
end

local zoneClass = {}
zoneClass.__index = zoneClass

function zoneClass:getID()
    return self.id
end

function zoneClass:getPlayers()
    local out = {}
    for _, p in pairs(self.players) do
        table.insert(out, p)
    end

    return out
end

function zoneClass:isNavigablePoint(p)
    return navigable(self, p.x, p.z)
end

function zoneClass:getFloorId()
    return 0
end

-- As the map server: the zone keeps the blocker set, bakes only when it changed, and the new navmesh
-- is installed at once with the next generation (in a zone with blockersAreWalls the blockers become
-- walls of the navmesh stand-in).
function zoneClass:setNavmeshBlockers(blockers, options)
    local key = {}
    for _, b in ipairs(blockers) do
        table.insert(key, table.concat(b, ','))
    end

    key = table.concat(key, ';')
    if key == self.blockerKey then
        return false
    end

    self.blockerKey = key
    table.insert(self.bakes, { blockers = blockers, options = options })
    self.navGen = self.navGen + 1
    if not self.blockersAreWalls then
        return true
    end

    self.walls = {}
    for _, w in ipairs(self.baseWalls or {}) do
        table.insert(self.walls, w)
    end

    for _, b in ipairs(blockers) do
        table.insert(self.walls, { b[1], b[2], b[3], b[4] })
    end

    return true
end

function zoneClass:getNavmeshGeneration()
    return self.navGen
end

local nextTarg = {}
function zoneClass:insertDynamicEntity(t)
    stats.inserts = stats.inserts + 1
    assert(t.objtype == xi.objType.NPC, 'objtype')
    assert(type(t.look) == 'string' and #t.look == 42 and t.look:match('^0x%x+$'), string.format('look %s', tostring(t.look)))
    assert(t.name and t.name:match('^[%w_]+$'), 'internal name')
    assert(type(t.packetName) == 'string' and #t.packetName >= 3 and #t.packetName <= 15, 'packet name')
    assert(t.releaseIdOnDisappear == true, 'releaseIdOnDisappear')
    if not navigable(self, t.x, t.z) then
        stats.offMeshSpawn = stats.offMeshSpawn + 1
    end

    nextTarg[self.id] = (nextTarg[self.id] or 0x700) + 1
    local e = setmetatable({
        id     = 0x1000000 + self.id * 4096 + nextTarg[self.id],
        zone   = self,
        name   = string.format('DE_%s', t.name),
        packet = t.packetName,
        look   = t.look,
        x      = t.x,
        y      = t.y,
        z      = t.z,
        rot    = t.rotation,
        spawnRot = t.rotation,
        isNpc  = true,
        speed  = 50,
        vars   = {},
        said   = {},
    }, entityClass)
    entities[e.id] = e
    self.npcs[e.id] = e
    local alive = 0
    for _ in pairs(self.npcs) do
        alive = alive + 1
    end

    stats.maxAlive[self.id] = math.max(stats.maxAlive[self.id] or 0, alive)
    return e
end

local function newZone(id, walls)
    local z = setmetatable({ id = id, players = {}, npcs = {}, walls = walls, baseWalls = walls, bakes = {}, blockerKey = '', navGen = 1 }, zoneClass)
    zones[id] = z
    return z
end

function GetZone(id)
    return zones[id]
end

function GetNPCByID(id)
    return entities[id]
end

local nextPlayer = 0
local function newPlayer(name)
    nextPlayer = nextPlayer + 1
    return setmetatable({ id = nextPlayer, name = name, vars = {}, said = {}, x = 0, y = 0, z = 0 }, entityClass)
end

local function putPlayer(player, zoneId, x, z)
    if player.zone then
        player.zone.players[player.id] = nil
    end

    player.vars = {} -- local vars do not survive zoning
    player.zone = zones[zoneId]
    player.x, player.z = x or 0, z or 0
    zones[zoneId].players[player.id] = player
end

local function removePlayer(player)
    -- logging out ends the player's timers
    for i = #timers, 1, -1 do
        if timers[i].entity == player then
            table.remove(timers, i)
        end
    end

    if player.zone then
        player.zone.players[player.id] = nil
        player.zone = nil
    end
end

local function aliveIn(zoneId)
    local n = 0
    for _ in pairs(zones[zoneId].npcs) do
        n = n + 1
    end

    return n
end

-- moves everyone along its path (speed / 10 yalms a second) and fires the timers that are due
local stepMs = 250
local function advance(ms, each)
    local stop = clock.ms + ms
    while clock.ms < stop do
        clock.ms = clock.ms + stepMs
        for _, e in pairs(entities) do
            -- frozen: caught on something; it keeps its path but does not move
            if e.path and not e.frozen then
                local dx, dz = e.path.x - e.x, e.path.z - e.z
                local d = math.sqrt(dx * dx + dz * dz)
                local step = e.speed / 10 * stepMs / 1000
                if d <= step then
                    e.x, e.y, e.z = e.path.x, e.path.y, e.path.z
                    e.path = nil
                elseif navigable(e.zone, e.x + dx / d * step, e.z + dz / d * step) then
                    e.x, e.z = e.x + dx / d * step, e.z + dz / d * step
                else
                    e.path = nil -- (no path finder here: a walk into a wall stops at it)
                end
            end
        end

        local due = {}
        for i = #timers, 1, -1 do
            if timers[i].at <= clock.ms then
                table.insert(due, table.remove(timers, i))
            end
        end

        table.sort(due, function(a, b)
            return a.at < b.at
        end)

        for _, t in ipairs(due) do
            if not t.entity.dead and (not t.entity.isNpc or entities[t.entity.id]) then
                t.fn(t.entity)
            end
        end

        if each then
            each()
        end
    end
end

-----------------------------------
-- The module, loaded as the server loads it
-----------------------------------
local registry = {}
Module = {}
Module.__index = Module
function Module:new(name)
    local mod = setmetatable({ name = name, overrides = {} }, Module)
    table.insert(registry, mod)
    return mod
end

function Module:addOverride(target, fn)
    self.overrides[target] = fn
end

local commands = {}
xi.module.registerCommand = function(name, t)
    commands[name] = t
end

package.preload['modules/module_utils'] = function()
    return true
end

local superCalls = 0
xi.player.onGameIn = function()
    superCalls = superCalls + 1
    return 'base result'
end

dofile('modules/local/lua/town_life.lua')
local engine = require('modules/local/lua/town_life/engine')
local realTowns = require('modules/local/lua/town_life/towns')
local realGates = require('modules/local/lua/town_life/gates')
local realLooks = require('modules/local/lua/town_life/looks')

local function onGameIn(player)
    local fn = registry[1].overrides['xi.player.onGameIn']
    setfenv(fn, setmetatable({ super = xi.player.onGameIn }, { __index = _G }))
    return fn(player, false, true)
end

local function resetWorld()
    for k in pairs(zones) do
        zones[k] = nil
    end

    for k in pairs(entities) do
        entities[k] = nil
    end

    for i = #timers, 1, -1 do
        timers[i] = nil
    end

    resetStats()
end

local function people(zoneId, kind)
    local area = engine.areas[zoneId]
    local out = {}
    if not area then
        return out
    end

    for id, person in pairs(area.members) do
        if kind == nil or person.kind == kind then
            out[id] = person
        end
    end

    return out
end

local function countOf(t)
    local n = 0
    for _ in pairs(t) do
        n = n + 1
    end

    return n
end

-----------------------------------
-- 0. The module registers itself as the server expects
-----------------------------------
do
    resetWorld()
    engine.setup()
    newZone(230)
    local p = newPlayer('Tester')
    putPlayer(p, 230)
    check('module: registered as town_life with an onGameIn override', registry[1] and registry[1].name == 'town_life' and registry[1].overrides['xi.player.onGameIn'] ~= nil)
    check('module: !townlife command registered for GMs', commands.townlife and commands.townlife.cmdprops.permission >= 1)
    local result = onGameIn(p)
    check('module: onGameIn calls the base function and returns its result', superCalls == 1 and result == 'base result')
    check('module: onGameIn starts the area plan (one player timer)', #timers == 1 and timers[1].entity == p)
    -- zoning out and back at once (local variables are cleared on zoning): still one plan loop
    putPlayer(p, 230)
    onGameIn(p)
    advance(25000)
    local loops = 0
    for _, t in ipairs(timers) do
        if t.entity == p then
            loops = loops + 1
        end
    end

    check('module: after coming back into the area at once, the player has one plan loop', loops == 1, loops)
    engine.removeAll()
    removePlayer(p)
end

-----------------------------------
-- 1. Schedule by hour
-----------------------------------
do
    local dock = { key = 'test_dock', race = 3, home = 231, work = 232, place = 'dock', from = 7, to = 17 }
    local function phaseName(h, z)
        local ph = engine.rolePhase(dock, h, z)
        return ph and ph.name or 'away'
    end

    check('schedule: a dockhand is at home (not out) at 5:00', phaseName(5, 231) == 'away' and phaseName(5, 232) == 'away')
    check('schedule: leaves the home area through the zone line at 6:00-6:30', phaseName(6.2, 231) == 'leave home' and engine.rolePhase(dock, 6.2, 231).exit == 'gate')
    check('schedule: arrives in the work area at 6:30 through the zone line', phaseName(6.6, 232) == 'work' and engine.rolePhase(dock, 6.6, 232).spawn == 'gate')
    check('schedule: at work 7:00-17:00, found at the work place by a player who comes later', phaseName(12, 232) == 'work' and engine.rolePhase(dock, 12, 232).spawn == 'work' and phaseName(12, 231) == 'away')
    check('schedule: gone from the work area at 17:00', phaseName(17, 232) == 'away')
    check('schedule: comes home 17:30-18:00 and goes in at the Mog House', phaseName(17.6, 231) == 'come home' and engine.rolePhase(dock, 17.6, 231).exit == 'door')
    check('schedule: at home again at 18:00', phaseName(18, 231) == 'away')

    -- the real plan of Southern San d'Oria, by hour
    resetWorld()
    engine.setup()
    newZone(230)
    local p = newPlayer('Tester')
    putPlayer(p, 230)
    setHour(3)
    onGameIn(p)
    advance(30000)
    local night = { adv = countOf(people(230, 'adventurer')), adults = countOf(people(230, 'adult')), kids = countOf(people(230, 'child')), workers = countOf(people(230, 'worker')) }
    check('schedule: 3:00 in Southern San d\'Oria: adventurers only (the night crowd of 10)', night.adv == 10 and night.adults == 0 and night.kids == 0 and night.workers == 0,
        string.format('adv %d adults %d kids %d workers %d', night.adv, night.adults, night.kids, night.workers))

    -- an adventurer's look: an adult race, a face of 0 to 15, and an outfit of the outfit tables
    local outfitGear = {}
    for _, byBracket in pairs(realLooks.outfits) do
        for _, list in pairs(byBracket) do
            for _, gear in ipairs(list) do
                outfitGear[gear] = true
            end
        end
    end

    local badLooks = 0
    for id in pairs(people(230, 'adventurer')) do
        local look = GetNPCByID(id).look
        local face, race = tonumber(look:sub(7, 8), 16), tonumber(look:sub(9, 10), 16)
        if
            race < xi.race.HUME_M or
            race > xi.race.GALKA or
            face > 15 or
            not outfitGear[look:sub(11)]
        then
            badLooks = badLooks + 1
        end
    end

    check('looks: every adventurer has an adult race, a face of 0 to 15 and an outfit from the tables', badLooks == 0, badLooks)

    -- the roles' names are kept for them while they are away, so no adventurer can take one
    local unreserved = 0
    for _, role in ipairs(realTowns.roles) do
        if not engine.areas[230].usedNames[engine.roleIdentity(role)] then
            unreserved = unreserved + 1
        end
    end

    check('roles: every role\'s name is reserved when the area is made, before any role is out', unreserved == 0, unreserved)

    setHour(12)
    advance(60000)
    local day = { adv = countOf(people(230, 'adventurer')), adults = countOf(people(230, 'adult')), kids = countOf(people(230, 'child')), workers = countOf(people(230, 'worker')) }
    local families = 0
    for _ in pairs(engine.areas[230].families) do
        families = families + 1
    end

    check('schedule: 12:00: both families out, 7 children at play, the tavern hand at work', families == 2 and day.kids >= 7 and day.workers == 1,
        string.format('families %d kids %d workers %d', families, day.kids, day.workers))
    check('schedule: 12:00: the day crowd fills what the townspeople leave of the cap', day.adv + day.adults + day.kids + day.workers <= engine.HARD_CAP and day.adv >= 10,
        string.format('adv %d total %d', day.adv, engine.areas[230].count))

    -- 16:00 the west well's children (9-16) go home; 17:00 the others; 19:00 the last family
    setHour(15.9)
    advance(5 * 60000)
    local playing = 0
    for _, person in pairs(people(230, 'child')) do
        if person.group and person.group.plan == 'play' and person.group.index == 2 then
            playing = playing + 1
        end
    end

    check('schedule: after 16:00 the west well\'s children have gone home', playing == 0, playing)
    local folkIds = {}
    for id, person in pairs(engine.areas[230].members) do
        if person.kind == 'adult' or person.kind == 'child' then
            folkIds[id] = true
        end
    end

    setHour(19.2)
    advance(4 * 60000)
    local folk = countOf(people(230, 'adult')) + countOf(people(230, 'child'))
    check('schedule: after 19:00 every family and child is home (in the Mog House)', folk == 0, folk)
    local doors, fades = 0, 0
    for id in pairs(folkIds) do
        if stats.gone[id] == 'door' then
            doors = doors + 1
        elseif stats.gone[id] == 'fade' then
            fades = fades + 1
        end
    end

    check('schedule: the families went in at the Mog House door, none faded out', doors > 0 and fades == 0, string.format('%d at the door, %d faded', doors, fades))
    check('schedule: no text emotes (quiet: motions only)', stats.textEmotes == 0, stats.textEmotes)
    check('schedule: no timer queued before initNpcAi', stats.timerBeforeAi == 0, stats.timerBeforeAi)
    removePlayer(p)
end

-----------------------------------
-- A small test town: open ground, a Mog House door, one family, one play area
-----------------------------------
local function testTown(opts)
    opts = opts or {}
    local towns =
    {
        [900] =
        {
            name     = 'Test Town',
            spots    = 'test',
            levels   = { [99] = 1 },
            folk     = opts.folk or { [xi.race.ELVAAN_M] = 1, [xi.race.ELVAAN_F] = 1 },
            speed    = { walk = 25, hurry = 40, play = 45 },
            crowd    = opts.crowd or { { from = 0, to = 24, count = 6 } },
            families = opts.families or { { from = 0, to = 24 } },
            play     = opts.play or { { name = 'square', x = 0, y = 0, z = 0, radius = 6, count = 3, from = 0, to = 24 } },
            places   = { desk = { x = 10, y = 0, z = 10, rot = 0 } },
        },
        roles = opts.roles or {},
    }
    local spots = { test = { [900] = {} } }
    for i = 1, opts.spotCount or 30 do
        local a = i * 0.7
        table.insert(spots.test[900], { kind = (i % 3 == 0) and 'rest' or 'idle', x = math.cos(a) * (10 + i * 2), y = 0, z = math.sin(a) * (10 + i * 2), rot = 0 })
    end

    for _, s in ipairs(opts.extraSpots or {}) do
        table.insert(spots.test[900], s)
    end

    local gates =
    {
        [900] = opts.gates or
        {
            { to = 900, x = 50, y = 0, z = 50, ax = 48, ay = 0, az = 48, arot = 0, px = 48, py = 0, pz = 48, prot = 0 },
            { to = 901, x = -60, y = 0, z = 0, ax = 0, ay = 0, az = 0, arot = 0, px = -55, py = 0, pz = 0, prot = 0 },
        },
    }
    return { towns = towns, spots = spots, gates = gates, looks = realLooks }
end

-----------------------------------
-- 2. Groups stay together
-----------------------------------
do
    resetWorld()
    engine.setup(testTown({ crowd = { { from = 0, to = 24, count = 0 } }, play = {}, spotCount = 40 }))
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(10)
    onGameIn(p)
    advance(5000)
    local area = engine.areas[900]
    local group = area and area.families[1]
    check('groups: a family is out', group ~= nil and #group.members >= 2, group and #group.members)
    local worst, worstPaused, walks, samples = 0, 0, 0, 0
    local lastTarget, leadAt, stillSince = nil, nil, 0
    advance(8 * 60000, function()
        if clock.ms % 1000 ~= 0 or not group or group.gone then
            return
        end

        local lead = GetNPCByID(group.leader.id)
        if not lead then
            return
        end

        samples = samples + 1
        if group.target ~= lastTarget then
            walks = walks + 1
            lastTarget = group.target
        end

        -- standing: the leader has not moved for 6 seconds
        if
            leadAt == nil or
            (lead.x - leadAt.x) ^ 2 + (lead.z - leadAt.z) ^ 2 > 0.01
        then
            leadAt, stillSince = { x = lead.x, z = lead.z }, clock.ms
        end

        for i = 2, #group.members do
            local e = GetNPCByID(group.members[i].id)
            if e then
                local d = math.sqrt((e.x - lead.x) ^ 2 + (e.z - lead.z) ^ 2)
                worst = math.max(worst, d)
                if clock.ms - stillSince >= 6000 then
                    worstPaused = math.max(worstPaused, d)
                end
            end
        end
    end)

    check('groups: the family strolled to several places in 8 minutes', walks >= 4, walks)
    check('groups: nobody of the family is ever more than 8 yalms from its leader', worst <= 8, string.format('%.1f', worst))
    check('groups: once the leader has stood for 6 seconds, all are within 4 yalms of it', worstPaused <= 4, string.format('%.1f', worstPaused))
    local kids, adults = 0, 0
    for _, person in ipairs(group.members) do
        local e = GetNPCByID(person.id)
        local race = e and tonumber(e.look:sub(9, 10), 16)
        if person.kind == 'child' then
            kids = kids + ((race == 29 or race == 30 or race == 31) and 1 or 0)
        else
            adults = adults + ((race and race >= 1 and race <= 8) and 1 or 0)
        end
    end

    check('groups: children have a child look (race 29-31), adults an adult one', kids >= 1 and adults >= 1 and kids + adults == #group.members, string.format('%d kids %d adults of %d', kids, adults, #group.members))

    -- the family goes home together at the end of its hours
    engine.setup(testTown({ crowd = { { from = 0, to = 24, count = 0 } }, play = {}, families = { { from = 8, to = 11 } } }))
    resetWorld()
    newZone(900)
    putPlayer(p, 900)
    setHour(10.8)
    onGameIn(p)
    advance(4000)
    local fam = engine.areas[900].families[1]
    local size = fam and #fam.members or 0
    local maxSpread = 0
    advance(3 * 60000, function()
        if fam and not fam.gone and fam.state == 'home' then
            local lead = GetNPCByID(fam.leader.id)
            for i = 2, #fam.members do
                local e = GetNPCByID(fam.members[i].id)
                if lead and e then
                    maxSpread = math.max(maxSpread, math.sqrt((e.x - lead.x) ^ 2 + (e.z - lead.z) ^ 2))
                end
            end
        end
    end)

    check('groups: at the end of its hours the family walks home together and goes in', size >= 2 and fam.gone and aliveIn(900) == 0 and maxSpread <= 8, string.format('size %d gone %s alive %d spread %.1f', size, tostring(fam and fam.gone), aliveIn(900), maxSpread))
    removePlayer(p)
end

-- couples: one man and one woman (Mithra are all women and Galka all men: their partner is a Hume)
do
    local partner =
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
    local couples, wrong = 0, 0
    for _ = 1, 6 do
        resetWorld()
        engine.setup(testTown({
            crowd    = { { from = 0, to = 24, count = 0 } },
            play     = {},
            folk     = { [xi.race.MITHRA] = 1, [xi.race.GALKA] = 1, [xi.race.ELVAAN_M] = 1 },
            families =
            {
                { from = 0, to = 24 }, { from = 0, to = 24 }, { from = 0, to = 24 }, { from = 0, to = 24 },
            },
        }))
        newZone(900)
        local p = newPlayer('Tester')
        putPlayer(p, 900)
        setHour(10)
        onGameIn(p)
        advance(4000)
        for _, group in pairs(engine.areas[900].families) do
            local adults = {}
            for _, person in ipairs(group.members) do
                if person.kind == 'adult' then
                    table.insert(adults, tonumber(GetNPCByID(person.id).look:sub(9, 10), 16))
                end
            end

            if #adults == 2 then
                couples = couples + 1
                if partner[adults[1]] ~= adults[2] then
                    wrong = wrong + 1
                end
            end
        end

        removePlayer(p)
    end

    check('groups: every couple is a man and a woman, a Hume partner for a Mithra or a Galka', couples > 0 and wrong == 0, string.format('%d couples, %d wrong', couples, wrong))
end


-- a family member caught on something: the leader waits WAIT_LIMIT, then puts it at its place and walks on
do
    resetWorld()
    engine.setup(testTown({ crowd = { { from = 0, to = 24, count = 0 } }, play = {}, spotCount = 40 }))
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(10)
    onGameIn(p)
    advance(5000)
    local group  = engine.areas[900].families[1]
    local caught = GetNPCByID(group.members[2].id)
    caught.frozen = true
    local targets, last = 0, nil
    advance(4 * 60000, function()
        if group.target ~= last then
            targets, last = targets + 1, group.target
        end
    end)

    local lead = GetNPCByID(group.leader.id)
    local d = math.sqrt((caught.x - lead.x) ^ 2 + (caught.z - lead.z) ^ 2)
    check('groups: with one of the family caught on something, the family still walks on (no endless wait)', targets >= 3, targets)
    check('groups: the one caught is put back at its place beside the leader', stats.placed > 0 and d <= 2 * engine.LAG_WAIT, string.format('placed %d, %.1f yalms', stats.placed, d))
    removePlayer(p)
end

-- the leader caught on something while walking: after WALK_GIVE_UP the family stops and goes on from there
do
    resetWorld()
    engine.setup(testTown({ crowd = { { from = 0, to = 24, count = 0 } }, play = {}, spotCount = 40 }))
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(10)
    onGameIn(p)
    advance(5000)
    local group = engine.areas[900].families[1]
    local lead  = GetNPCByID(group.leader.id)
    advance(60000, function()
        if group.state == 'walk' and not lead.frozen then
            lead.frozen = true
        end
    end)

    local walkingSince = clock.ms
    local longest = 0
    advance(4 * 60000, function()
        if group.state ~= 'walk' then
            walkingSince = clock.ms
        end

        longest = math.max(longest, clock.ms - walkingSince)
    end)

    -- (120 s, engine.WALK_GIVE_UP, plus the leader's check interval)
    check('groups: a leader caught while walking stops after about 2 minutes (no endless walk)', lead.frozen and longest <= 125 * 1000, string.format('%.0f s', longest / 1000))
    removePlayer(p)
end

-- going home: each of the family goes in when it reaches the door itself, not when the leader does
do
    local far, wentIn, families = 0, 0, 0
    for _ = 1, 4 do
        resetWorld()
        engine.setup(testTown({ crowd = { { from = 0, to = 24, count = 0 } }, play = {}, families = { { from = 8, to = 11 }, { from = 8, to = 11 } } }))
        newZone(900)
        local p = newPlayer('Tester')
        putPlayer(p, 900)
        setHour(10.8)
        onGameIn(p)
        advance(4000)
        local ids = {}
        for _, group in pairs(engine.areas[900].families) do
            families = families + 1
            for _, person in ipairs(group.members) do
                table.insert(ids, person.id)
            end
        end

        advance(4 * 60000)
        for _, id in ipairs(ids) do
            local at = stats.goneAt[id]
            if stats.gone[id] == 'door' and at then
                wentIn = wentIn + 1
                if math.sqrt((at.x - 48) ^ 2 + (at.z - 48) ^ 2) > engine.GATE_REACHED + 0.5 then
                    far = far + 1
                end
            end
        end

        removePlayer(p)
    end

    check('groups: everyone of a family who goes in at the door is at the door when they go in', families > 0 and wentIn > families and far == 0,
        string.format('%d families, %d went in, %d of them away from the door', families, wentIn, far))
end

-----------------------------------
-- 3. Paths stay on the navmesh
-----------------------------------
do
    resetWorld()
    -- a wall through the town; two crowd spots and part of the play area inside it
    -- (the play area's centre is inside it, within 2 yalms of its edge)
    local wall = { { -3, 8, 30, 13 } }
    engine.setup(testTown({
        crowd      = { { from = 0, to = 24, count = 12 } },
        play       = { { name = 'square', x = 0, y = 0, z = 12, radius = 7, count = 4, from = 0, to = 24 } },
        extraSpots =
        {
            { kind = 'idle', x = 5, y = 0, z = 11, rot = 0 },
            { kind = 'idle', x = 20, y = 0, z = 12, rot = 0 },
        },
    }))
    newZone(900, wall)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(12)
    onGameIn(p)
    advance(10 * 60000)
    local inside = 0
    for _, s in ipairs(engine.areas[900].spots) do
        if not navigable(zones[900], s.x, s.z) then
            inside = inside + 1
        end
    end

    check('navmesh: crowd spots inside the wall are moved onto the walking map', inside == 0, inside)
    check('navmesh: no walk was sent to a goal off the walking map', stats.offMeshGoals == 0, stats.offMeshGoals)
    check('navmesh: nobody was put down off the walking map', stats.offMeshSpawn == 0, stats.offMeshSpawn)
    check('navmesh: people walked (the check saw walks)', stats.inserts > 10, stats.inserts)

    -- in a zone without a navmesh (isNavigablePoint says yes everywhere) the spots are used as they are
    resetWorld()
    engine.setup(testTown({ crowd = { { from = 0, to = 24, count = 5 } } }))
    newZone(900)
    putPlayer(p, 900)
    onGameIn(p)
    advance(20000)
    check('navmesh: without a navmesh nothing is moved or dropped', #engine.areas[900].spots == 30, #engine.areas[900].spots)
    removePlayer(p)
end

-----------------------------------
-- 4. Despawn and respawn on a zone change
-----------------------------------
do
    resetWorld()
    engine.setup()
    newZone(230)
    newZone(231)
    newZone(232)
    local p = newPlayer('Tester')
    putPlayer(p, 230)
    setHour(12)
    onGameIn(p)
    advance(30000)
    local before = {}
    for id in pairs(zones[230].npcs) do
        before[id] = true
    end

    check('zoning: Southern San d\'Oria has people while the player is there', aliveIn(230) > 0, aliveIn(230))
    putPlayer(p, 231)
    onGameIn(p)
    advance(4 * 60000)
    check('zoning: the player left: after 4 minutes Southern still has its people (removed only after 5)', aliveIn(230) > 0, aliveIn(230))
    check('zoning: Northern San d\'Oria has made its people for the player', aliveIn(231) > 0, aliveIn(231))
    advance(80000)
    check('zoning: 5 minutes after the player left, Southern\'s people are gone', aliveIn(230) == 0 and engine.areas[230] == nil, aliveIn(230))
    putPlayer(p, 230)
    onGameIn(p)
    advance(30000)
    local fresh, reused = 0, 0
    for id in pairs(zones[230].npcs) do
        fresh = fresh + 1
        if before[id] then
            reused = reused + 1
        end
    end

    check('zoning: back in Southern, its people are made again (new entities)', fresh > 0 and reused == 0, string.format('%d made, %d old', fresh, reused))
    removePlayer(p)

    -- a role across areas: the dockhand lives in Northern and works in Port
    resetWorld()
    engine.setup()
    newZone(231)
    newZone(232)
    local north = newPlayer('North')
    local port  = newPlayer('Port')
    putPlayer(north, 231, -150, 250)
    putPlayer(port, 232, 0, -60)
    setHour(6.0)
    onGameIn(north)
    onGameIn(port)
    local seen = {}
    local function dockhandIn(zoneId)
        for id, person in pairs(people(zoneId, 'worker')) do
            if person.role.key == 'dockhand' then
                return GetNPCByID(id), person
            end
        end

        return nil
    end

    local leftNorth, arrivedPort, atDock = false, false, false
    advance(3 * 60000, function()
        local e = dockhandIn(231)
        if e then
            seen.north = e.packet
        elseif seen.north then
            leftNorth = true
        end

        local w = dockhandIn(232)
        if w then
            seen.port = w.packet
            arrivedPort = true
            local dock = realTowns[232].places.dock
            if math.sqrt((w.x - dock.x) ^ 2 + (w.z - dock.z) ^ 2) < 2 then
                atDock = true
            end
        end
    end)

    check('zoning: 6:00 the dockhand comes out in Northern and walks out through the zone line to Port', seen.north ~= nil and leftNorth, tostring(seen.north))
    check('zoning: 6:30 the same person comes into Port through the zone line and walks to the dock', arrivedPort and atDock and seen.port == seen.north, string.format('%s / %s', tostring(seen.port), tostring(seen.north)))
    setHour(16.9)
    local leftPort, cameHome, wentIn = false, false, false
    local back
    advance(6 * 60000, function()
        local w = dockhandIn(232)
        if not w and arrivedPort then
            leftPort = true
        end

        local e, person = dockhandIn(231)
        if e then
            cameHome = true
            back = e.packet
        elseif cameHome then
            wentIn = true
        end
    end)

    check('zoning: 17:00 the dockhand leaves Port through the zone line', leftPort)
    check('zoning: 17:30 the dockhand comes into Northern and goes into the Mog House', cameHome and wentIn and back == seen.north, tostring(back))
    removePlayer(north)
    removePlayer(port)
end


-- leaving: only a zone line within LEAVE_RANGE, also when the give-up time is changed (a time, not a distance)
do
    resetWorld()
    local giveUp = engine.GIVE_UP
    engine.GIVE_UP = 1000
    engine.setup(testTown({
        crowd = { { from = 0, to = 12, count = 14 }, { from = 12, to = 24, count = 0 } },
        play  = {},
        families = {},
        gates =
        {
            { to = 900, x = 50, y = 0, z = 50, ax = 48, ay = 0, az = 48, arot = 0, px = 48, py = 0, pz = 48, prot = 0 },
            { to = 901, x = -60, y = 0, z = 0, ax = 0, ay = 0, az = 0, arot = 0, px = -55, py = 0, pz = 0, prot = 0 },
            { to = 902, x = 400, y = 0, z = 0, ax = 0, ay = 0, az = 0, arot = 0, px = 395, py = 0, pz = 0, prot = 0 },
        },
    }))
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(11.8)
    onGameIn(p)
    advance(20000)
    local toFar, left = 0, 0
    local seen = {}
    advance(8 * 60000, function()
        for id, e in pairs(entities) do
            if e.path and e.path.x > 300 and not seen[id] then
                seen[id] = true
                toFar = toFar + 1
            end
        end
    end)

    for _ in pairs(stats.gone) do
        left = left + 1
    end

    engine.GIVE_UP = giveUp
    check('leaving: nobody walks to a zone line further than LEAVE_RANGE (the give-up time does not change it)', left > 0 and toFar == 0, string.format('%d left, %d to the far line', left, toFar))
    removePlayer(p)
end

-- a role whose way out cannot be found is not counted as made and gets no think of its own
do
    resetWorld()
    local realNav = require('modules/local/lua/town_life/nav_guard')
    local blockDoor = false
    local nav = setmetatable({
        snap = function(ref, point, anchor, mode)
            if blockDoor and math.abs(point.x - 48) < 1 and math.abs(point.z - 48) < 1 then
                return point.x, point.y, point.z, 'failed'
            end

            return realNav.snap(ref, point, anchor, mode)
        end,
    }, { __index = realNav })
    local given = testTown({
        crowd    = { { from = 0, to = 24, count = 0 } },
        play     = {},
        families = {},
        gates    =
        {
            { to = 900, x = 50, y = 0, z = 50, ax = 48, ay = 0, az = 48, arot = 0, px = 48, py = 0, pz = 48, prot = 0 },
        },
        -- lives here, works in 901: at 7:00-7:30 it comes out of the door and walks to the line to 901
        roles    =
        {
            { key = 'walker', race = xi.race.HUME_M, home = 900, work = 901, place = 'desk', from = 8, to = 9 },
        },
    })
    given.nav = nav
    engine.setup(given)
    newZone(900)
    local zone = zones[900]
    setHour(3)
    engine.tick(zone, true)
    -- there is no line to 901 here, so its way out is the door; and the door cannot be reached
    blockDoor = true
    setHour(7.2)
    local made = engine.tick(zone, true)
    local thinks = 0
    for _, t in ipairs(timers) do
        if t.entity.isNpc and t.entity.zone == zone then
            thinks = thinks + 1
        end
    end

    check('roles: a role that cannot get out is not counted as made', made == 0, made)
    check('roles: and only its fade is queued (no think on someone removed)', thinks <= 1, thinks)
    check('roles: and it is not kept as the area\'s role', engine.areas[900].roles.walker == nil)
end

-- the real zone lines: someone coming in faces into this area (Southern from Northern, and back)
do
    resetWorld()
    engine.setup()
    newZone(230)
    newZone(231)
    local south = newPlayer('South')
    local north = newPlayer('North')
    putPlayer(south, 230)
    putPlayer(north, 231)
    local function arrival(zoneId, key)
        for id, person in pairs(people(zoneId, 'worker')) do
            if person.role.key == key then
                return GetNPCByID(id) or nil
            end
        end

        return nil
    end

    setHour(7.6) -- the groom comes into Northern from Southern (z6f0)
    onGameIn(north)
    advance(4000)
    local groom = arrival(231, 'groom')
    setHour(9.6) -- the tavern hand comes into Southern from Northern (z6e4)
    onGameIn(south)
    advance(4000)
    local hand = arrival(230, 'tavern_hand')
    check('zone lines: the groom comes into Northern facing 192 (z6f0\'s facing on arrival here)', groom and groom.spawnRot == 192, groom and groom.spawnRot)
    check('zone lines: the tavern hand comes into Southern facing 64 (z6e4\'s facing on arrival here)', hand and hand.spawnRot == 64, hand and hand.spawnRot)
    removePlayer(south)
    removePlayer(north)
end

-----------------------------------
-- 5. The cap per area
-----------------------------------
do
    resetWorld()
    engine.setup(testTown({
        crowd    = { { from = 0, to = 24, count = 100 } },
        -- townspeople alone want up to 8 x 5 + 3 x 10 = 70 places
        families =
        {
            { from = 0, to = 24 }, { from = 0, to = 24 }, { from = 0, to = 24 }, { from = 0, to = 24 },
            { from = 0, to = 24 }, { from = 0, to = 24 }, { from = 0, to = 24 }, { from = 0, to = 24 },
        },
        play =
        {
            { name = 'a', x = 0, y = 0, z = 0, radius = 6, count = 10, from = 0, to = 24 },
            { name = 'b', x = 30, y = 0, z = 0, radius = 6, count = 10, from = 0, to = 24 },
            { name = 'c', x = -30, y = 0, z = 0, radius = 6, count = 10, from = 0, to = 24 },
        },
        spotCount = 120,
    }))
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(10)
    onGameIn(p)
    local overCount = 0
    advance(10 * 60000, function()
        if engine.areas[900] and engine.areas[900].count ~= aliveIn(900) then
            overCount = overCount + 1
        end
    end)

    check('cap: never more than 40 people alive in the area', stats.maxAlive[900] <= engine.HARD_CAP, stats.maxAlive[900])
    check('cap: the area is full (the cap is reached, not just undershot)', stats.maxAlive[900] == engine.HARD_CAP, stats.maxAlive[900])
    check('cap: the count kept matches the people alive', overCount == 0, overCount)
    local folk = countOf(people(900, 'adult')) + countOf(people(900, 'child'))
    check('cap: townspeople get their places before the crowd (adventurers make room)', folk >= 20, folk)
    removePlayer(p)
end

-----------------------------------
-- 6. Cleanup when the area empties
-----------------------------------
do
    resetWorld()
    engine.setup(testTown())
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(12)
    onGameIn(p)
    advance(60000)
    local had = aliveIn(900)
    removePlayer(p) -- logs out
    advance(4 * 60000)
    local still = aliveIn(900)
    local inserts = stats.inserts
    advance(2 * 60000)
    local left = 0
    for _, t in ipairs(timers) do
        if t.entity.isNpc and t.entity.zone.id == 900 then
            left = left + 1
        end
    end

    check('cleanup: people were out while the player was there', had > 0, had)
    check('cleanup: nobody new is made while the area is empty', stats.inserts == inserts and still <= had, string.format('%d -> %d', inserts, stats.inserts))
    check('cleanup: 5 minutes after the area empties everyone is removed', aliveIn(900) == 0, aliveIn(900))
    check('cleanup: the area record is dropped and no timer of its people is left', engine.areas[900] == nil and left == 0, left)
    advance(5 * 60000)
    check('cleanup: and it stays empty', aliveIn(900) == 0 and stats.inserts == inserts)
end

-----------------------------------
-- 7. The switch
-----------------------------------
do
    resetWorld()
    xi.settings.main.TOWN_LIFE = false
    engine.setup(testTown())
    newZone(900)
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    onGameIn(p)
    advance(60000)
    check('switch: with main.TOWN_LIFE false nobody is made', stats.inserts == 0, stats.inserts)
    xi.settings.main.TOWN_LIFE = true
    onGameIn(p)
    advance(30000)
    check('switch: true (as in settings) turns it on', aliveIn(900) > 0)
    p.gm = 1
    commands.townlife.onTrigger(p, 'off')
    advance(60000)
    check('switch: !townlife off removes everyone and nothing comes back', aliveIn(900) == 0 and #p.said == 1, aliveIn(900))
    xi.settings.main.TOWN_LIFE = 1
    removePlayer(p)
end

-----------------------------------
-- 8. The San d'Oria data
-----------------------------------
do
    local ok, why = true, nil
    for _, role in ipairs(realTowns.roles) do
        local work = realTowns[role.work]
        if not (work and work.places[role.place]) then
            ok, why = false, string.format('%s: no place %s', role.key, role.place)
        end

        if role.home ~= role.work then
            local there, back = false, false
            for _, g in ipairs(realGates[role.home] or {}) do
                there = there or (g.to == role.work and g.px ~= nil)
            end

            for _, g in ipairs(realGates[role.work] or {}) do
                back = back or (g.to == role.home and g.px ~= nil)
            end

            if not (there and back) then
                ok, why = false, string.format('%s: no zone line between %d and %d', role.key, role.home, role.work)
            end
        end

        if role.from - 1 < 0 or role.to + 1 > 24 or role.from >= role.to then
            ok, why = false, string.format('%s: hours %d-%d', role.key, role.from, role.to)
        end
    end

    check('data: every role has its place and a zone line both ways between home and work', ok, why)
    local doors = 0
    for _, zoneId in ipairs({ 230, 231, 232 }) do
        for _, g in ipairs(realGates[zoneId]) do
            if g.to == zoneId then
                doors = doors + 1
            end
        end
    end

    check('data: each San d\'Oria area has a Mog House door', doors == 3, doors)
    local names = {}
    local distinct = true
    for _, role in ipairs(realTowns.roles) do
        local name, look = engine.roleIdentity(role)
        local again = engine.roleIdentity(role)
        if names[name] or again ~= name or look == nil then
            distinct = false
        end

        names[name] = true
    end

    check('data: every role has its own name and look, the same each time', distinct)
    local peak = {}
    for _, zoneId in ipairs({ 230, 231, 232 }) do
        local town = realTowns[zoneId]
        local most = 0
        for h = 0, 23.5, 0.5 do
            local n = 0
            for _, band in ipairs(town.crowd) do
                if h >= band.from and h < band.to then
                    n = n + band.count
                end
            end

            for _, f in ipairs(town.families) do
                if h >= f.from and h < f.to then
                    n = n + 5
                end
            end

            for _, pa in ipairs(town.play) do
                if h >= pa.from and h < pa.to then
                    n = n + pa.count
                end
            end

            for _, role in ipairs(realTowns.roles) do
                if engine.rolePhase(role, h, zoneId) then
                    n = n + 1
                end
            end

            most = math.max(most, n)
        end

        peak[zoneId] = most
    end

    check('data: the planned peak of each area fits the cap (largest families)', peak[230] <= 40 and peak[231] <= 40 and peak[232] <= 40,
        string.format('Southern %d, Northern %d, Port %d', peak[230], peak[231], peak[232]))
    print(string.format('     planned peaks: Southern %d, Northern %d, Port %d', peak[230], peak[231], peak[232]))
end


-----------------------------------
-- Obstacles: market stalls, tables, crates and event decorations the navmeshes lack
-----------------------------------
do
    resetWorld()
    engine.setup()
    for _, zoneId in ipairs({ 230, 231, 232 }) do
        newZone(zoneId)
    end

    local realObstacles = require('modules/local/lua/town_life/obstacles')
    local seasonal = registry[1].overrides['xi.events.handler.checkSeasonalEvents']
    check('obstacles: the module hooks the seasonal event check', type(seasonal) == 'function')
    local function seasonalCheck()
        setfenv(seasonal, setmetatable({ super = xi.events.handler.checkSeasonalEvents }, { __index = _G }))
        seasonal()
    end

    seasonalCheck()
    local baked = true
    for _, zoneId in ipairs({ 230, 231, 232 }) do
        local bakes = zones[zoneId].bakes
        local static = realObstacles.static[zoneId]
        if #bakes ~= 1 or #static == 0 or #bakes[1].blockers ~= #static then
            baked = false
        end
    end

    check('obstacles: each San d\'Oria area\'s navmesh is baked with its stalls, tables and crates', baked)

    -- a Starlight tree shown in Southern San d'Oria (Victory Square, the one by Home Point #2)
    local tree = setmetatable({ id = 0x10E6F01, zone = zones[230], x = 34.944, y = 2.069, z = -30.738, rot = 42, vars = {}, said = {} }, entityClass)
    tree.getModelId = function()
        return 1245
    end

    tree.getStatus = function()
        return xi.status.NORMAL
    end

    entities[tree.id] = tree
    xi.events.starlightCelebration = { entities = { tree.id } }
    seasonalCheck()
    local bakes = zones[230].bakes
    local covered = false
    for _, b in ipairs(#bakes == 2 and bakes[2].blockers or {}) do
        if
            b[1] <= tree.x + 2 and
            tree.x + 2 <= b[3] and
            b[2] <= tree.z and
            tree.z <= b[4] and
            math.abs(b[5] - tree.y) < 0.01
        then
            covered = true
        end
    end

    check('obstacles: a shown Starlight tree is baked into its area\'s navmesh (its fence two yalms from the trunk)',
        #bakes == 2 and #bakes[2].blockers == #realObstacles.static[230] + #realObstacles.models[1245] and covered,
        string.format('%d bakes', #bakes))
    check('obstacles: the other areas are not baked again', #zones[231].bakes == 1 and #zones[232].bakes == 1)
    seasonalCheck()
    check('obstacles: nothing changed, nothing is baked again', #zones[230].bakes == 2)

    xi.events.starlightCelebration = { entities = {} }
    entities[tree.id] = nil
    seasonalCheck()
    check('obstacles: the event over, the area is baked without the tree',
        #zones[230].bakes == 3 and #zones[230].bakes[3].blockers == #realObstacles.static[230])

    check('obstacles: the areas are baked with the town\'s edge error', zones[230].bakes[3].options.maxSimplificationError == engine.NAV_EDGE_ERROR)

    -- town life turned off: the areas are handed no blockers, so the server goes back to the plain navmesh
    xi.settings.main.TOWN_LIFE = false
    engine.setup()
    zones[230].bakes = {}
    seasonalCheck()
    check('obstacles: with town life off the areas\' blockers are taken away',
        #zones[230].bakes == 1 and #zones[230].bakes[1].blockers == 0 and zones[231].blockerKey == '' and zones[232].blockerKey == '',
        string.format('%d bakes', #zones[230].bakes))
    seasonalCheck()
    check('obstacles: with town life off and no blockers, nothing is baked again', #zones[230].bakes == 1)
    xi.settings.main.TOWN_LIFE = 1

    -- turned off with the command: the blockers go at once
    engine.setup()
    seasonalCheck()
    local gm = newPlayer('Gm')
    putPlayer(gm, 230)
    commands.townlife.onTrigger(gm, 'off')
    check('obstacles: !townlife off takes the blockers away', zones[230].blockerKey == '' and zones[231].blockerKey == '')
    commands.townlife.onTrigger(gm, 'on')

    check('obstacles: !townlife on hands them back', zones[230].blockerKey ~= '')
    removePlayer(gm)
    xi.events.starlightCelebration = nil
end

-----------------------------------
-- A new navmesh: the area's spots, gates and play centres are put on it
-----------------------------------
do
    resetWorld()
    local obstacles = { static = {}, models = {} }
    local town = testTown({
        crowd = { { from = 0, to = 24, count = 12 } },
        play  = { { name = 'square', x = 0, y = 0, z = 12, radius = 7, count = 4, from = 0, to = 24 } },
    })
    town.obstacles = obstacles
    engine.setup(town)
    newZone(900).blockersAreWalls = true
    local p = newPlayer('Tester')
    putPlayer(p, 900)
    setHour(12)
    onGameIn(p)
    advance(60000)
    local area = engine.areas[900]
    local before = area and #area.spots or 0
    local box = { -40, 6, 40, 16, 0 }
    local holder
    for _, person in pairs(area and area.members or {}) do
        local s = person.spot
        if
            s and
            s.x >= box[1] and
            s.x <= box[3] and
            s.z >= box[2] and
            s.z <= box[4]
        then
            holder = person
        end
    end

    -- a stall put up across the town, over the play area's centre and some crowd spots
    obstacles.static[900] = { box }
    advance(engine.TICK_MS + 1000)
    local inside = 0
    for _, s in ipairs(area and area.spots or {}) do
        if not navigable(zones[900], s.x, s.z) then
            inside = inside + 1
        end
    end

    check('new navmesh: the area\'s blockers were handed over and baked', zones[900].navGen == 2, zones[900].navGen)
    check('new navmesh: the crowd spots are put on it again (none inside the new obstacle)', area ~= nil and inside == 0 and #area.spots * 2 >= before,
        string.format('%d of %d inside', inside, #(area and area.spots or {})))
    check('new navmesh: someone whose spot is now inside the obstacle has none (chooses again)',
        holder ~= nil and (holder.spot == nil or navigable(zones[900], holder.spot.x, holder.spot.z)))
    local centre = area and area.playAt[1]
    check('new navmesh: the play area\'s centre is put on it again', centre ~= nil and (centre == false or navigable(zones[900], centre.x, centre.z)),
        centre and string.format('%.1f,%.1f', centre.x, centre.z))
    check('new navmesh: the area records the navmesh it is on', area ~= nil and area.navGen == 2)
    removePlayer(p)
end

print(string.format('\n%d passed, %d failed', passes, failures))
os.exit(failures == 0 and 0 or 1)

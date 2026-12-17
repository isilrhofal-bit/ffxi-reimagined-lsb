-----------------------------------
-- Runs the zone-in functions of real Zone.lua files, without the map server or the database,
-- and prints each player:entityVisualPacket() call as a tab-separated line:
--   <zone id> <visual id> <entity>
-- where <entity> is "player" when the call passes the player, "none" when it passes nothing
-- (the packet's caster and target ids are then 0, see 0x039_mapschedulor.cpp), and "other"
-- for anything else. player:entityVisualPacketInRange(), which sends the visual on the player
-- to the player and to every character in range, prints "player+near".
--
-- It calls the zone script functions that the map server calls at a zone-in, in its order:
-- 1. onInstanceZoneIn(player, instance), in an instance zone only: the client's 0x00A
--    (src/map/packets/c2s/0x00a_login.cpp:111) calls destZone->IncreaseZoneCounter, which in a
--    CZoneInstance (src/map/zone_instance.cpp:194) calls luautils::OnInstanceZoneIn (line 239).
--    A zone is a CZoneInstance when its data/zones/<zone>/zone.yaml type holds instanced
--    (src/map/utils/zoneutils.cpp:889, CreateZone), and this reads the same file.
-- 2. onZoneIn(player, prevZone), at every zone-in (0x00a_login.cpp:124, luautils::OnZoneIn).
--    Its return is a cutscene id, which decides no visual, so it is not used here.
-- 3. afterZoneIn(player), at every zone-in: 0x00a_login.cpp:181 queues zoneutils::AfterZoneIn
--    4 s later for every zone-in, instance and Mog House included, and it calls
--    luautils::AfterZoneIn (src/map/utils/zoneutils.cpp:1639).
-- Steps 2 and 3 go through InteractionGlobal (scripts/globals/interaction/interaction_lookup.lua,
-- onHandler), which always runs the zone's function for these two; mission and quest handlers
-- that run beside it send no 0x039 (no entityVisualPacket outside scripts/zones and commands).
-- A Mog House entry takes the same path with player:inMogHouse() true; the 0x00A sent for it
-- carries LoginState MYROOM (src/map/packets/s2c/0x00a_login.cpp:213).
--
-- With no arguments it runs Pso'Xja (9), The Shrouded Maw (10) and Full Moon Fountain (170).
-- Arguments name other zones as <zone id>=<script>, or <zone id>:moghouse=<script> for a zone-in
-- into the zone's Mog House (player:inMogHouse() true); <zone id> is then printed as given:
--   luajit tools/mogsafe/changes/zone_visuals_1217/zone_in_visuals.lua
--   luajit tools/mogsafe/changes/zone_visuals_1217/zone_in_visuals.lua 35=scripts/zones/The_Garden_of_RuHmet/Zone.lua
--
-- An argument <zone id>:event:<csid>:<option>=<Zone.lua>[@<NPC script>[@<NPC id>]] runs the end of
-- an event in place of a zone-in, as the map server does when the client's 0x05B ends it:
-- 1. GP_CLI_COMMAND_EVENTEND::process (src/map/packets/c2s/0x05b_eventend.cpp:61) calls
--    luautils::OnEventFinish(PChar, EventPara, EndPara) for Mode End (0); the result is
--    currentEvent->option when the script set one (line 42), which these events do not.
-- 2. luautils::OnEventFinish (src/map/lua/luautils.cpp:2977) loads onEventFinish with
--    LoadEventScript (line 6016): the function of currentEvent->scriptFile, else of the instance's
--    file, else of the zone's Zone.lua. scriptFile is the NPC's script for an event an NPC
--    started (OnTrigger and OnTrade, luautils.cpp:2897 and 3047), Zone.lua for a trigger area's
--    (OnTriggerAreaEnter, line 2793), and empty for a zone-in's, which onZoneIn does not set
--    (line 2669; endCurrentEvent clears it, src/map/event_info.h:43). With an NPC script given,
--    its onEventFinish is used when it has one, else the zone's; neither is an instance here.
-- 3. It passes that function to InteractionGlobal.onEventFinish with currentEvent->targetEntity
--    as npc. interaction_lookup.lua runs, in this order: the onEventFinish[csid] handlers of the
--    zone's sections in the mission and quest files, each whose section check passes
--    (runHandlersInData, scripts/globals/interaction/interaction_lookup.lua:291 and 297); then
--    the action they return, if any (line 406); then always the function of step 2 (line 407).
--    The harness runs the same order: every onEventFinish[csid] handler of the zone in every file
--    under scripts/missions and scripts/quests that names the zone (xi.zone.<NAME>), without the
--    section checks, so it runs at least the handlers the server would; then the function of
--    step 2. A file that names the zone and fails to load stops the harness with an error.
-- 4. After OnEventFinish, process() queues 0x052 (0x05b_eventend.cpp:73), and
--    MapNetworking::handle_incoming_packet sends the queued packets in its reply to the client's
--    datagram (send_parse, src/map/map_networking.cpp:154, right after dispatch at line 597).
--    A player:setPos(..., zone) only marks the change (requestedZoneChange,
--    src/map/lua/lua_base_entity.cpp:3697); the zone tick acts on it later (zone_entities.cpp:1984)
--    and clears the packets still queued then (clearPacketList, line 2213) before SendToZone. So
--    every visual queued during the event end, before or after the setPos, goes out with the
--    reply; one sent later by a timer, after a zone change was requested, would be lost.
--    A zone change prints as a line "zone:<zone id>" with entity "player".
-- npc is a stand-in for the NPC id given, else nil. A visual on an NPC prints as "npc:<id>" when
-- player:entityVisualPacket() sends it to the player, and as "near:<id>" when SendEntityVisualPacket()
-- sends it to everyone in range.
--
-- An argument <zone id>:trigger=<Zone.lua>@<NPC script>@<NPC id> runs a character talking to an
-- NPC (c2s 0x01A, Talk) in place of a zone-in: CAIContainer::Trigger
-- (src/map/ai/ai_container.cpp:151) calls luautils::OnTrigger (src/map/lua/luautils.cpp:2864),
-- which passes the onTrigger of scripts/zones/<zone>/npcs/<NPC name>.lua to
-- InteractionGlobal.onTrigger; that runs the NPC script's function when no mission or quest
-- handler takes the talk (scripts/globals/interaction/interaction_lookup.lua:431, onHandler), and
-- with no NPC script it returns -1 (line 455). A return of -1 makes the NPC a plain door, which
-- CTriggerState opens at once and closes 7 s later (src/map/ai/states/trigger_state.cpp:33).
-- An argument <zone id>:area:<trigger area id>=<Zone.lua> runs a character entering a trigger
-- area: CZone (src/map/zone.cpp:1414) calls luautils::OnTriggerAreaEnter (luautils.cpp:2774),
-- which runs the zone's onTriggerAreaEnter through InteractionGlobal.
-- For both, the zone's IDs.lua runs first, as the map server runs it when it loads the zone
-- (PopulateIDLookups, luautils.cpp:1458), with GetFirstID and GetTableOfIDs answering from
-- data/zones/<zone>/npcs.yaml (NPC names only: a mob name gives nil). The NPCs keep their
-- animation (at the start the animation: of npcs.yaml, as zoneutils.cpp:190 sets it from the
-- dataset, close_door when it has none) and local variables, and each change of an NPC's
-- animation prints as a line "anim:<animation value>" with entity "npc:<id>" and its delay: by
-- setAnimation(), by the plain door above, and by openDoor(seconds), which opens a closed door
-- at once and closes it after the seconds (7 when none), as CLuaBaseEntity::openDoor queues it
-- (src/map/lua/lua_base_entity.cpp:2485). Lines of these two modes carry the delay column.
--
-- In the trigger and area modes, a player:setPos() without a zone, which sends the character its
-- new position at once (GP_SERV_COMMAND_WPOS, src/map/lua/lua_base_entity.cpp, setPos), prints as
-- a line "wpos" with entity "player" and its delay.
--
-- An argument <zone id>:timing=<Zone.lua> runs a zone-in as the default mode does, and its lines
-- carry two more columns: the delay in milliseconds and the packet it counts from. onZoneIn and
-- onInstanceZoneIn run at the client's 0x00A ("0x00A", delay 0); afterZoneIn runs 4000 ms after it
-- (0x00a_login.cpp queues it with queueAction_t(4000ms)); onGameOk runs when the client's 0x00C
-- (GAMEOK) arrives (GP_CLI_COMMAND_GAMEOK::process calls luautils::OnGameOk), so its lines count
-- from "0x00C". Timers of the player (player:timer) add their delay in every mode.
--
-- An argument <zone id>:mob=<Zone.lua>@<mob script>@<mob id> runs a mob's onMobSpawn, then the
-- WEAPONSKILL_STATE_EXIT listeners it added, with the mob's local variable specialNightmare set to
-- 1 and the skill NIGHTMARE_1 (The Shrouded Maw's Diabolos, whose tiles drop after it). The
-- zone's IDs.lua runs first as in the trigger mode; GetFirstID answers mob names too, from the
-- spawns of data/zones/<zone>/mobs.yaml (script, else template). Lines carry the delay column.
--
-- test_zone_visuals.py (and ../zone_visuals_all_1217/test_zone_visuals_all.py) run it from the
-- repository root and compare the lines with the retail zone-ins of their evidence.jsonl;
-- ../event_visuals_1217/test_event_visuals.py does the same for event ends.
-----------------------------------

-- A table that answers every missing key with another such table, for the globals a zone
-- script reads when it loads (xi.zone.X, zones[...], ID.npc.X) and for the modules it
-- requires. The zone-in functions under test only send visuals, so none of these values is
-- used by them.
local function anything()
    return setmetatable({}, {
        __index = function(t, key)
            local value = anything()
            rawset(t, key, value)
            return value
        end,

        -- Functions of the globals, such as xi.helm.onZoneIn or xi.moghouse.onMoghouseZoneEvent.
        __call = function()
            return anything()
        end,
    })
end

-- Whether the zone of a script (scripts/zones/<Name>/Zone.lua) is an instance zone, from
-- data/zones/<name>/zone.yaml as the server reads it.
local function isInstanceZone(script)
    local name = script:match('([^/]+)/Zone%.lua$'):lower()
    local file = assert(io.open(string.format('data/zones/%s/zone.yaml', name), 'r'))
    local text = file:read('*a')
    file:close()

    local types = text:match('\ntype:%s*(%b[])') or text:match('^type:%s*(%b[])') or ''
    return types:find('instanced') ~= nil
end

xi = anything()

-- xi.zone from data/enums/zone.yaml, as the server builds it: the upper-case name to the zone id.
xi.zone = {}
for line in io.lines('data/enums/zone.yaml') do
    local name, id = line:match('^%s+([%w_]+):%s+(%d+)%s*$')
    if name then
        xi.zone[name:upper()] = tonumber(id)
    end
end

-- Mission:new and Quest:new for the mission and quest files: an object whose methods do
-- nothing and return a stand-in, and whose sections the file fills.
local function container(areaId, id)
    return setmetatable({ areaId = areaId, missionId = id, questId = id }, { __index = function(t, key)
        return function()
            return anything()
        end
    end })
end

Mission = {}
Quest = {}

function Mission:new(areaId, id)
    return container(areaId, id)
end

function Quest:new(areaId, id)
    return container(areaId, id)
end

-- xi.animation from data/enums/animation.yaml, as the server builds it: the upper-case name to
-- the value (open_door 8, close_door 9).
xi.animation = {}
for line in io.lines('data/enums/animation.yaml') do
    local name, value = line:match('^%s+([%w_]+):%s+(%d+)%s*$')
    if name then
        xi.animation[name:upper()] = tonumber(value)
    end
end

-- xi.status from data/enums/status.yaml the same way (normal 0, update 1, disappear 2).
xi.status = {}
for line in io.lines('data/enums/status.yaml') do
    local name, value = line:match('^%s+([%w_]+):%s+(%d+)%s*$')
    if name then
        xi.status[name:upper()] = tonumber(value)
    end
end

xi.settings = { main = { ENABLE_COP_ZONE_CAP = 0 } }
xi.effect = { LEVEL_RESTRICTION = 143 }
zones = anything()
require = function(name)
    return anything()
end

local targets = {}
if #arg == 0 then
    targets =
    {
        { id = '9',   script = 'scripts/zones/PsoXja/Zone.lua' },
        { id = '10',  script = 'scripts/zones/The_Shrouded_Maw/Zone.lua' },
        { id = '170', script = 'scripts/zones/Full_Moon_Fountain/Zone.lua' },
    }
else
    for _, argument in ipairs(arg) do
        local id, script = argument:match('^(%d+[:%w]*)=(.+)$')
        local target = { id = id, script = script, moghouse = id:find(':moghouse') ~= nil }
        local csid, option = id:match(':event:(%d+):(%d+)$')
        if csid then
            local zoneScript, npcScript, npcId = script:match('^([^@]+)@?([^@]*)@?(%d*)$')
            target.script = zoneScript
            target.event  = { csid = tonumber(csid), option = tonumber(option), npcScript = npcScript, npcId = tonumber(npcId) }
        end

        if id:find(':trigger$') then
            local zoneScript, npcScript, npcId = script:match('^([^@]+)@([^@]+)@(%d+)$')
            target.script  = zoneScript
            target.trigger = { npcScript = npcScript, npcId = tonumber(npcId) }
        end

        if id:find(':timing$') then
            target.timing = true
        end

        if id:find(':mob$') then
            local zoneScript, mobScript, mobId = script:match('^([^@]+)@([^@]+)@(%d+)$')
            target.script = zoneScript
            target.mob    = { script = mobScript, id = tonumber(mobId) }
        end

        local area = id:match(':area:(%d+)$')
        if area then
            target.area = tonumber(area)
        end

        table.insert(targets, target)
    end
end

-- Each visual a script sends prints as a line. A line of an event end carries a fourth column,
-- the milliseconds after the end at which the visual is sent: 0, or the sum of the npc:timer()
-- delays the call runs in.
local current = nil
local delay = 0
local origin = '0x00A'

local function emit(command, who)
    if current.timing then
        print(string.format('%s\t%s\t%s\t%d\t%s', current.id, command, who, delay, origin))
    elseif current.event or current.trigger or current.area or current.mob then
        print(string.format('%s\t%s\t%s\t%d', current.id, command, who, delay))
    else
        print(string.format('%s\t%s\t%s', current.id, command, who))
    end
end

-- A stand-in NPC: its id, and timer() running the function at once with the delay added.
-- Methods no test needs answered return nil. In the trigger and area modes it also keeps its
-- animation and local variables, prints each change of animation, and is the same object for
-- every GetNPCByID() of its id within one run.
local npcs = {}

-- The zone's NPCs as the map server loads them from data/zones/<zone>/npcs.yaml
-- (src/map/data/datasets/zones/npcs/dataset.cpp, decode): id to { script, animation, status, door }.
-- An NPC without animation: has none (0), one without status: is Disappear (kDefaultStatus,
-- dataset.cpp:43). door is whether its look is a door (look: type: door, MODEL_DOOR).
local zoneNpcs = {}

-- Whether characters see an NPC at all. SpawnNPCs spawns an NPC for a character only when its
-- status is Normal or Update (CNpcEntity::spawnable). A door that npcs.yaml leaves at Disappear
-- is loaded Normal with HideFlag (CNpcEntity::setLoadedStatus, src/map/entities/npc_entity.cpp;
-- retail sends such a door with HideFlag, ../door_status_1217), and an entity update goes only to
-- characters that have the entity spawned (hasEntitySpawned, zone_entities.cpp:1529). A 0x039
-- on an NPC that is not spawned names an entity the client does not have. So a visual or an
-- animation change on such an NPC prints its entity as "unspawned:<id>", and one on an id the
-- zone has no NPC for (zoneutils::GetEntity finds nothing, luautils.cpp:1566) as "missing:<id>".
local function npcEntity(prefix, id)
    local data = zoneNpcs[id]
    if not data then
        return string.format('missing:%d', id)
    end

    -- A door loaded with Disappear is put in the world with HideFlag (CNpcEntity::setLoadedStatus).
    local hideFlagDoor = data.door and data.status == xi.status.DISAPPEAR
    if
        data.status ~= xi.status.NORMAL and
        data.status ~= xi.status.UPDATE and
        not hideFlagDoor
    then
        return string.format('unspawned:%d', id)
    end

    return string.format('%s:%d', prefix, id)
end

local function makeNpc(id)
    local data = zoneNpcs[id] or {}
    local npc = setmetatable({ npcId = id, animation = data.animation or xi.animation.CLOSE_DOOR, vars = {} }, { __index = function(t, key)
        return function()
        end
    end })

    function npc:getID()
        return self.npcId
    end

    function npc:timer(ms, func)
        delay = delay + ms
        func(self)
        delay = delay - ms
    end

    if current and (current.trigger or current.area or current.mob) then
        function npc:getAnimation()
            return self.animation
        end

        function npc:setAnimation(animation)
            if animation ~= self.animation then
                self.animation = animation
                emit(string.format('anim:%d', animation), npcEntity('npc', self.npcId))
            end
        end

        function npc:openDoor(seconds)
            if self.animation == xi.animation.CLOSE_DOOR then
                self:setAnimation(xi.animation.OPEN_DOOR)
                self:timer((seconds or 7) * 1000, function(door)
                    door:setAnimation(xi.animation.CLOSE_DOOR)
                end)
            end
        end

        function npc:getLocalVar(name)
            return self.vars[name] or 0
        end

        function npc:setLocalVar(name, value)
            self.vars[name] = value
        end
    end

    return npc
end

function GetNPCByID(id)
    if not npcs[id] then
        npcs[id] = makeNpc(id)
    end

    return npcs[id]
end

-- luautils::SendEntityVisualPacket (src/map/lua/luautils.cpp:1562): the 0x039 with the NPC as
-- caster and target, to every character in range of the NPC.
function SendEntityVisualPacket(npcId, command)
    emit(command, npcEntity('near', npcId))
end

-- GetFirstID and GetTableOfIDs for a zone's IDs.lua: the ids of the NPCs of
-- data/zones/<zone>/npcs.yaml whose script has the name, in id order, as the map server's
-- lookup lists them (PopulateIDLookups, luautils.cpp:1300). Mobs are not read.
local function readZoneNpcs(script)
    local name = script:match('^(.+)/Zone%.lua$'):match('([^/]+)$'):lower()
    local path = string.format('data/zones/%s/npcs.yaml', name)
    zoneNpcs = {}
    local file = io.open(path, 'r')
    if not file then
        return
    end

    file:close()

    local id = nil
    for line in io.lines(path) do
        local entry = line:match('^  (%d+):%s*$')
        if entry then
            id = tonumber(entry)
            zoneNpcs[id] = { animation = xi.animation.NONE, status = xi.status.DISAPPEAR }
        end

        local npcScript = line:match('^    script:%s+(%S+)%s*$')
        if npcScript and id then
            zoneNpcs[id].script = npcScript
        end

        local animation = line:match('^      animation:%s+(%S+)%s*$')
        if animation and id then
            zoneNpcs[id].animation = xi.animation[animation:upper()]
        end

        local status = line:match('^    status:%s+(%S+)%s*$')
        if status and id then
            zoneNpcs[id].status = xi.status[status:upper()]
        end

        if id and line:match('^        type:%s+door%s*$') then
            zoneNpcs[id].door = true
        end
    end
end

local function loadZoneIds(script)
    local zoneDir = script:match('^(.+)/Zone%.lua$')
    local lookup = {}
    local ids = {}
    for npcId in pairs(zoneNpcs) do
        table.insert(ids, npcId)
    end

    -- Mob spawns of mobs.yaml: an entry "  <id>:" under spawns:, named by its script: or, without
    -- one, its template:.
    local mobPath = string.format('data/%s/mobs.yaml', zoneDir:gsub('^scripts/', ''):lower())
    local mobFile = io.open(mobPath, 'r')
    local mobNames = {}
    if mobFile then
        mobFile:close()
        local inSpawns = false
        local mobId = nil
        for line in io.lines(mobPath) do
            if line:match('^%S') then
                inSpawns = line:match('^spawns:') ~= nil
            end

            local entry = inSpawns and line:match('^  (%d+):%s*$')
            if entry then
                mobId = tonumber(entry)
            end

            local template = inSpawns and mobId and line:match('^    template:%s+(%S+)%s*$')
            if template then
                mobNames[mobId] = mobNames[mobId] or template
            end

            local mobScript = inSpawns and mobId and line:match('^    script:%s+(%S+)%s*$')
            if mobScript then
                mobNames[mobId] = mobScript
            end
        end
    end

    for mobId in pairs(mobNames) do
        table.insert(ids, mobId)
    end

    table.sort(ids)
    for _, npcId in ipairs(ids) do
        local npcScript = zoneNpcs[npcId] and zoneNpcs[npcId].script or mobNames[npcId]
        if npcScript then
            lookup[npcScript] = lookup[npcScript] or {}
            table.insert(lookup[npcScript], npcId)
        end
    end

    function GetFirstID(npcName)
        return lookup[npcName] and lookup[npcName][1]
    end

    function GetTableOfIDs(npcName)
        return lookup[npcName]
    end

    -- utils.slice() and the like over mob tables, which are not read.
    utils = utils or anything()

    -- switch() of the server's scripts/utils/common.lua, which zone functions call.
    if not switch then
        dofile('scripts/utils/common.lua')
    end

    dofile(string.format('%s/IDs.lua', zoneDir))
end

for _, zone in ipairs(targets) do
    current = zone
    npcs = {}
    readZoneNpcs(zone.script)
    if zone.trigger or zone.area or zone.mob then
        loadZoneIds(zone.script)
    end

    origin = '0x00A'
    delay = 0

    local zoneObject = dofile(zone.script)
    -- Methods a zone-in function calls that no test needs answered return nil.
    local player = setmetatable({}, { __index = function(t, key)
        return function()
        end
    end })

    -- CLuaBaseEntity::entityVisualPacketInRange (src/map/lua/lua_base_entity.cpp): the 0x039 on
    -- the player to the player and to every character in range (CHAR_INRANGE_SELF).
    function player:entityVisualPacketInRange(command)
        emit(command, 'player+near')
    end

    function player:entityVisualPacket(command, entity)
        local who = 'other'
        if entity == nil then
            who = 'none'
        elseif entity == self then
            who = 'player'
        elseif type(entity) == 'table' and entity.npcId then
            who = string.format('npc:%d', entity.npcId)
        end

        emit(command, who)
    end

    function player:getCharVar(name)
        return 0
    end

    function player:addStatusEffect(effect, params)
    end

    function player:addListener(event, name, func)
    end

    function player:getInstance()
        return anything()
    end

    function player:inMogHouse()
        return zone.moghouse == true
    end

    function player:getPos()
        return { x = 1, y = 1, z = 1, rot = 0 }
    end

    -- A fifth argument asks for a zone change (step 4). Without one, the trigger and area modes
    -- print the position sent to the character (wpos).
    function player:setPos(x, y, z, rot, zoneId)
        if type(zoneId) == 'number' then
            emit(string.format('zone:%d', zoneId), 'player')
        elseif zone.trigger or zone.area then
            emit('wpos', 'player')
        end
    end

    -- CLuaBaseEntity::timer: the function after the milliseconds, run here at once with the delay
    -- added, as for an NPC.
    function player:timer(ms, func)
        delay = delay + ms
        func(self)
        delay = delay - ms
    end

    -- A mob's spawn, then its listeners for the end of a weapon skill (Nightmare).
    if zone.mob then
        local listeners = {}
        local mob = setmetatable({ vars = {} }, { __index = function(t, key)
            return function()
            end
        end })

        function mob:getID()
            return zone.mob.id
        end

        function mob:getLocalVar(name)
            return self.vars[name] or 0
        end

        function mob:setLocalVar(name, value)
            self.vars[name] = value
        end

        function mob:addListener(event, name, func)
            if event == 'WEAPONSKILL_STATE_EXIT' then
                table.insert(listeners, func)
            end
        end

        math.randomInt = math.randomInt or function(low, high)
            return low
        end

        local entity = dofile(zone.mob.script)
        entity.onMobSpawn(mob)
        mob:setLocalVar('specialNightmare', 1)
        for _, listener in ipairs(listeners) do
            listener(mob, xi.mobSkill.NIGHTMARE_1, true)
        end

        goto continue
    end

    -- A talk to an NPC: its script's onTrigger; -1 opens it as a plain door.
    if zone.trigger then
        local npc = GetNPCByID(zone.trigger.npcId)
        -- No NPC script file: OnTrigger's function is nil, as getCachedFileFunction gives it.
        local onTrigger = nil
        local file = io.open(zone.trigger.npcScript, 'r')
        if file then
            file:close()
            onTrigger = dofile(zone.trigger.npcScript).onTrigger
        end

        if not onTrigger or onTrigger(player, npc) == -1 then
            npc:openDoor(7)
        end

        goto continue
    end

    -- Entering a trigger area: the zone's onTriggerAreaEnter.
    if zone.area then
        local triggerArea = { areaId = zone.area }
        function triggerArea:getTriggerAreaID()
            return self.areaId
        end

        zoneObject.onTriggerAreaEnter(player, triggerArea)
        goto continue
    end

    -- The end of an event: the function LoadEventScript finds, with the NPC stand-in as npc.
    local event = zone.event
    if event then
        local npc = nil
        if event.npcId then
            npc = makeNpc(event.npcId)
        end

        -- The mission and quest handlers first (step 3).
        local zoneId = tonumber(zone.id:match('^(%d+)'))
        local zoneName = nil
        for name, id in pairs(xi.zone) do
            if id == zoneId then
                zoneName = name
            end
        end

        local files = io.popen('find scripts/missions scripts/quests -name "*.lua" | sort')
        for path in files:lines() do
            local file = assert(io.open(path, 'r'))
            local text = file:read('*a')
            file:close()

            if zoneName and text:find(string.format('xi.zone.%s]', zoneName), 1, true) then
                local ok, object = pcall(dofile, path)
                if not ok then
                    error(string.format('%s: %s', path, object))
                end

                for _, section in ipairs(type(object) == 'table' and rawget(object, 'sections') or {}) do
                    local handlers = section[zoneId] and section[zoneId].onEventFinish
                    if handlers and handlers[event.csid] then
                        handlers[event.csid](player, event.csid, event.option, npc)
                    end
                end
            end
        end

        files:close()

        local onEventFinish = zoneObject.onEventFinish
        if event.npcScript ~= '' then
            local npcObject = dofile(event.npcScript)
            onEventFinish = npcObject.onEventFinish or onEventFinish
        end

        if onEventFinish then
            onEventFinish(player, event.csid, event.option, npc)
        end

        goto continue
    end

    if isInstanceZone(zone.script) and zoneObject.onInstanceZoneIn then
        zoneObject.onInstanceZoneIn(player, anything())
    end

    if zoneObject.onZoneIn then
        zoneObject.onZoneIn(player, 0)
    end

    if zoneObject.afterZoneIn then
        delay = 4000
        zoneObject.afterZoneIn(player)
        delay = 0
    end

    if zoneObject.onGameOk then
        origin = '0x00C'
        zoneObject.onGameOk(player)
    end

    ::continue::
end

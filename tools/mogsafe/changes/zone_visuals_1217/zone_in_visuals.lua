-----------------------------------
-- Runs the zone-in functions of real Zone.lua files, without the map server or the database,
-- and prints each player:entityVisualPacket() call as a tab-separated line:
--   <zone id> <visual id> <entity>
-- where <entity> is "player" when the call passes the player, "none" when it passes nothing
-- (the packet's caster and target ids are then 0, see 0x039_mapschedulor.cpp), and "other"
-- for anything else.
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
-- test_zone_visuals.py (and ../zone_visuals_all_1217/test_zone_visuals_all.py) run it from the
-- repository root and compare the lines with the retail zone-ins of their evidence.jsonl.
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
        local id, script = argument:match('^(%d+[:%a]*)=(.+)$')
        table.insert(targets, { id = id, script = script, moghouse = id:find(':moghouse') ~= nil })
    end
end

for _, zone in ipairs(targets) do
    local zoneObject = dofile(zone.script)
    -- Methods a zone-in function calls that no test needs answered return nil.
    local player = setmetatable({}, { __index = function(t, key)
        return function()
        end
    end })

    function player:entityVisualPacket(command, entity)
        local who = 'other'
        if entity == nil then
            who = 'none'
        elseif entity == self then
            who = 'player'
        end

        print(string.format('%s\t%s\t%s', zone.id, command, who))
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

    if isInstanceZone(zone.script) and zoneObject.onInstanceZoneIn then
        zoneObject.onInstanceZoneIn(player, anything())
    end

    if zoneObject.onZoneIn then
        zoneObject.onZoneIn(player, 0)
    end

    if zoneObject.afterZoneIn then
        zoneObject.afterZoneIn(player)
    end
end

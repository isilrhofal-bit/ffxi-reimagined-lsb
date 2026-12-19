-----------------------------------
-- Town life: keeps the townspeople on the walking map (navmesh).
-- Ported from XI: Forever Offline by Hurami89 (https://github.com/Hurami89/xi-forever-offline-server,
-- commit bbda0afa46, modules/custom/lua/nav_guard.lua). GPL-3.0, the same as this project.
-- Changed: only the parts its crowds use (snap, watch, forget); the bot player and owner checks
-- are left out (this server has neither), and nothing is put in a global.
--
-- Every place the module sends someone to, and every place it puts someone, is asked for a spot on
-- the walking map first (snap). watch() is called from a person's own think: someone standing off the
-- map (inside a wall) is walked back to its last good spot, and put there if that does not work.
--
-- From the engine it uses zone:isNavigablePoint({ x, y, z }) (NavMesh::validPosition: a polygon within
-- 0.5 yalms sideways and 1 yalm up or down) and zone:getFloorId. A zone without a navmesh answers yes for
-- every point, so nothing changes there. If a call errors, every function falls back to what it was
-- given: it can never stop the server.
-----------------------------------
local nav = {}

nav.on         = true -- false: snap() hands back what it was given, watch() does nothing
nav.watchEvery = 3    -- seconds between two checks of one person
nav.walkAfter  = 3    -- bad checks in a row before the person is walked back
nav.placeAfter = 6    -- bad checks in a row before it is put there
nav.segStep    = 0.75 -- yalms between two samples of a straight line

local state = {} -- [entity id] = { at, bad, good = { x, y, z, zone } }

local function zoneOf(ref)
    if ref == nil then
        return nil
    end

    if type(ref) == 'number' then
        local ok, zone = pcall(GetZone, ref)
        return ok and zone or nil
    end

    local ok, zone = pcall(function()
        if ref.isNavigablePoint then
            return ref
        end

        return ref:getZone()
    end)

    return ok and zone or nil
end

-- true and the floor height found, false, or nil when it cannot be told
local heights = { 0, 1.5, -1.5 }
local function probe(zone, x, y, z)
    if
        zone == nil or
        x == nil or
        y == nil or
        z == nil or
        zone.isNavigablePoint == nil
    then
        return nil
    end

    for _, dy in ipairs(heights) do
        local ok, res = pcall(zone.isNavigablePoint, zone, { x = x, y = y + dy, z = z })
        if not ok then
            return nil
        end

        if res then
            return true, y + dy
        end
    end

    return false
end

-- on the map, or within a yalm of it (someone standing beside a wall: the map stops short of walls)
local beside = { { 1, 0 }, { -1, 0 }, { 0, 1 }, { 0, -1 } }
local function onOrNear(zone, x, y, z)
    -- on the map (true) or cannot be told (nil): that is the answer
    local ok = probe(zone, x, y, z)
    if ok or ok == nil then
        return ok
    end

    for _, d in ipairs(beside) do
        if probe(zone, x + d[1], y, z + d[2]) then
            return true
        end
    end

    return false
end

-- Is the straight line a to b on the map the whole way? The map has a gap at every wall.
local function segClear(zone, a, b)
    local dx, dy, dz = b.x - a.x, b.y - a.y, b.z - a.z
    local n = math.floor(math.sqrt(dx * dx + dz * dz) / nav.segStep)
    for i = 1, n do
        local f  = i / (n + 1)
        local ok = probe(zone, a.x + dx * f, a.y + dy * f, a.z + dz * f)
        if ok == nil then
            return nil
        end

        if not ok then
            return false
        end
    end

    return true
end

local function floorOf(zone, x, y, z)
    if zone == nil or zone.getFloorId == nil then
        return nil
    end

    local ok, id = pcall(zone.getFloorId, zone, { x = x, y = y, z = z })
    if ok and type(id) == 'number' and id ~= 0 then
        return id
    end

    return nil
end

-- a spot beside an anchor counts only on the same map piece with a clear line to it
local function acceptBeside(zone, anchor, x, y, z)
    if anchor == nil then
        return true
    end

    local fa, fc = floorOf(zone, anchor.x, anchor.y, anchor.z), floorOf(zone, x, y, z)
    if fa and fc and fa ~= fc then
        return false
    end

    return segClear(zone, anchor, { x = x, y = y, z = z }) ~= false
end

local function ring(zone, cx, cy, cz, r, towards, anchor)
    local base = towards or 0
    for i = 0, 7 do
        local k  = (i % 2 == 0) and (i / 2) or -((i + 1) / 2)
        local a  = base + k * math.pi / 4
        local x  = cx + r * math.cos(a)
        local z  = cz + r * math.sin(a)
        local ok, gy = probe(zone, x, cy, z)
        if ok and acceptBeside(zone, anchor, x, gy, z) then
            return x, gy, z
        end
    end

    return nil
end

-- A spot on the walking map for the wanted spot `cand` ({ x, y, z }), near `anchor` (a spot known to
-- be good, or nil). prefer = 'anchor' (placements: pull the spot in towards the anchor first, and only
-- on its map piece in a clear line) or 'goal' (moves: look around the goal first; the path finder
-- walks round corners to it). Returns x, y, z and how: 'ok', 'unknown', 'moved', 'anchor' or 'failed'.
function nav.snap(zoneRef, cand, anchor, prefer)
    if not nav.on or cand == nil then
        return cand and cand.x, cand and cand.y, cand and cand.z, 'unknown'
    end

    local okAll, rx, ry, rz, how = pcall(function()
        local zone = zoneOf(zoneRef)
        local near = (prefer ~= 'goal') and anchor or nil
        local ok, gy = probe(zone, cand.x, cand.y, cand.z)
        if ok == nil then
            return cand.x, cand.y, cand.z, 'unknown'
        end

        if ok and acceptBeside(zone, near, cand.x, gy, cand.z) then
            return cand.x, gy, cand.z, 'ok'
        end

        local function towardsAnchor()
            if anchor == nil then
                return nil
            end

            for _, f in ipairs({ 0.75, 0.5, 0.25 }) do
                local x = anchor.x + (cand.x - anchor.x) * f
                local y = anchor.y + (cand.y - anchor.y) * f
                local z = anchor.z + (cand.z - anchor.z) * f
                local good, py = probe(zone, x, y, z)
                if good and acceptBeside(zone, near, x, py, z) then
                    return x, py, z
                end
            end

            return nil
        end

        local function aroundGoal()
            local dir = anchor and math.atan2(anchor.z - cand.z, anchor.x - cand.x) or 0
            for _, r in ipairs({ 1, 2 }) do
                local x, y, z = ring(zone, cand.x, cand.y, cand.z, r, dir, near)
                if x then
                    return x, y, z
                end
            end

            return nil
        end

        local first, second = towardsAnchor, aroundGoal
        if prefer == 'goal' then
            first, second = aroundGoal, towardsAnchor
        end

        local x, y, z = first()
        if not x then
            x, y, z = second()
        end

        if x then
            return x, y, z, 'moved'
        end

        -- (changed from the original) the anchor only when it is on the map itself
        if anchor and probe(zone, anchor.x, anchor.y, anchor.z) then
            return anchor.x, anchor.y, anchor.z, 'anchor'
        end

        return cand.x, cand.y, cand.z, 'failed'
    end)

    if not okAll then
        return cand.x, cand.y, cand.z, 'unknown'
    end

    return rx, ry, rz, how
end

-- Called from a person's own think (any rate: it checks every nav.watchEvery seconds). Someone off the
-- walking map is walked back to its last good spot after nav.walkAfter bad checks, and put there after
-- nav.placeAfter. Returns true when it moved the person.
function nav.watch(npc)
    if not nav.on or npc == nil then
        return false
    end

    local okAll, moved = pcall(function()
        local id = npc:getID()
        local st = state[id]
        if st == nil then
            st = {}
            state[id] = st
        end

        local now = GetSystemTime()
        if now < (st.at or 0) then
            return false
        end

        st.at = now + nav.watchEvery

        local zone   = npc:getZone()
        local zoneId = npc:getZoneID()
        local p      = npc:getPos()
        if zone == nil or p == nil then
            return false
        end

        local ok = onOrNear(zone, p.x, p.y, p.z)
        if ok == nil then
            return false
        end

        if ok then
            st.good = { x = p.x, y = p.y, z = p.z, zone = zoneId }
            st.bad  = 0
            return false
        end

        st.bad = (st.bad or 0) + 1
        local to = st.good and st.good.zone == zoneId and st.good or nil
        if to == nil or st.bad < nav.walkAfter then
            return false
        end

        if st.bad < nav.placeAfter then
            if st.bad == nav.walkAfter then
                npc:pathTo(to.x, to.y, to.z)
                print(string.format('[town_life] %s is off the walking map at (%.1f %.1f %.1f) in zone %d: walking it back', npc:getName(), p.x, p.y, p.z, zoneId))
                return true
            end

            return false
        end

        npc:clearPath()
        npc:setPos(to.x, to.y, to.z, p.rot or 0)
        st.bad = 0
        print(string.format('[town_life] %s was off the walking map in zone %d: put back at (%.1f %.1f %.1f)', npc:getName(), zoneId, to.x, to.y, to.z))
        return true
    end)

    return okAll and moved or false
end

-- forget a person (removed)
function nav.forget(id)
    state[id] = nil
end

return nav

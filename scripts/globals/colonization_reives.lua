-----------------------------------
--  Colonization Reives
-- https://www.bg-wiki.com/ffxi/Category:Reive#Colonization_Reive
-- https://wiki.ffo.jp/html/28105.html
-----------------------------------
xi = xi or {}
xi.reives = xi.reives or {}

-- NOTE: Reives collision blockers act like doors and blockers in other parts of the game.
--       One NPC acts as the visual element and another acts as the collision
--       blocker.
-- NOTE: Some zones have the collision and visual combined into one NPC (See Khamihr Drifts for an example).

-- Retail steps of a Colonization Reive, from one capture (Yahse Hunting Grounds reive [2], 2026-12-10,
-- retail-ref/pktlog-2026-12-10/pktlog_20261210_194812.log), times after the last obstacle's defeat:
--   join:  a player who comes near gets 7175 (joined) and 7037 (alter egos), the reive music in slots 0-3
--          and Reive Mark (511) with the reive's gate id; the reive's mobs carry the same gate id while it runs.
--   end:   0 s    the defenders go to status 2 (despawn) with their HP unchanged; each participant gets the points,
--                 7186 (bayld), 6395 (item), loses Reive Mark (206) and gets 7182 (victorious).
--          0.9 s  the music returns to the zone's; the first collision NPC opens.
--          6.6 s  the other collision NPC opens.
--          8.4 s  the defenders fade out (0x038 'kesu').

-- Trigger area ids of the reives' join areas: this base plus the reive number, clear of the zones' own areas.
local triggerAreaBase = 1000

-- End step timings in milliseconds, after the last obstacle's defeat.
local musicRestoreDelay   = 900
local firstDoorDelay      = 900
local otherDoorDelay      = 6600
local defenderDespawnDelay = 8400

local function getReiveData(zoneID, reiveNum)
    local zoneData = xi.reives.zoneData[zoneID]
    if not zoneData or not zoneData.reive[reiveNum] then
        return nil, nil
    end

    return zoneData, zoneData.reive[reiveNum]
end

-----------------------------------
-- Whether a reive is running: set when its obstacles spawn, cleared when the last one is defeated.
-----------------------------------
xi.reives.isActive = function(zoneID, reiveNum)
    local zone = GetZone(zoneID)

    return zone ~= nil and zone:getLocalVar(string.format('[reive]active_%d', reiveNum)) == 1
end

local function setActive(zoneID, reiveNum, active)
    local zone = GetZone(zoneID)
    if zone then
        zone:setLocalVar(string.format('[reive]active_%d', reiveNum), active and 1 or 0)
    end
end

-----------------------------------
-- The join area: a cylinder around the mean spawn position of the reive's obstacles.
-- A reive's data can set its own radius; the zone's or the global one applies otherwise.
-----------------------------------
xi.reives.getArea = function(zoneID, reiveNum)
    local zoneData, reiveData = getReiveData(zoneID, reiveNum)
    if not reiveData then
        return nil
    end

    local x, z, count = 0, 0, 0
    for _, id in ipairs(reiveData.obstacles) do
        local mob = GetMobByID(id)
        if mob then
            local pos = mob:getSpawnPos()
            x     = x + pos.x
            z     = z + pos.z
            count = count + 1
        end
    end

    if count == 0 then
        return nil
    end

    return
    {
        x      = x / count,
        z      = z / count,
        radius = reiveData.radius or zoneData.joinRadius or xi.reives.JOIN_RADIUS,
    }
end

-----------------------------------
-- Fetches the the mob ID of obstacles and returns the reive table number they belong to.
-- Used to track which obstacle IDs belong to which reives in the mob script.
-----------------------------------
xi.reives.findReiveNumByObstacle = function(zoneID, obstacleId)
    -- Access the zone data based on the zoneID
    local zoneData = xi.reives.zoneData[zoneID]

    if zoneData then
        -- Iterate through each reive in the zone's reive table.
        for reiveNum, reiveData in pairs(zoneData.reive) do
            -- Check if the obstacleId matches any of the obstacle IDs in the associated reive.
            for _, id in pairs(reiveData.obstacles) do
                if id == obstacleId then
                    return reiveNum
                end
            end
        end
    end

    -- Return nil if no matching reive was found
    return nil
end

-----------------------------------
-- Iterates through mobs located in the reive's obstacle table and tracks how many are active.
-- Used to track reive progress before triggering battle end/cleanup.
-----------------------------------
xi.reives.checkObjectiveStatus = function(zoneID, reiveNum)
    local _, reiveData = getReiveData(zoneID, reiveNum)
    if not reiveData then
        return false
    end

    -- Iterate over each obstacle in the reive's obstacle table.
    for _, id in ipairs(reiveData.obstacles) do
        local mob = GetMobByID(id)

        -- Ensure the mob is valid before calling isDead.
        if mob and not mob:isDead() then
            return false -- No need to check further if any obstacle is alive.
        end
    end

    return true -- If all obstacles are dead, return true (reive is completed)
end

-----------------------------------
-- Puts the reive's gate id on one of its mobs (retail 0x00E: the gate id in Flags2 from the reive's start).
-- Defenders stay idle until attacked and do not link (retail: wasps beside the fight stayed status 0).
-----------------------------------
-- The Reive Mark power ties a reive's participants to its mobs: players, mobs, pets and trusts can only fight
-- entities with the same confrontation power, so the power is the reive's number within its zone.
local function markMob(mob, reiveNum, isDefender)
    if not mob:hasStatusEffect(xi.effect.REIVE_MARK) then
        mob:addStatusEffect(xi.effect.REIVE_MARK, { power = reiveNum, subPower = xi.reives.GATE_ID, origin = mob, silent = true })
    end

    if isDefender then
        mob:setMobMod(xi.mobMod.NO_AGGRO, 1)
        mob:setMobMod(xi.mobMod.NO_LINK, 1)
    end
end

-----------------------------------
-- Added to a reive obstacle's spawn script. Handles spawning and respawning of reives.
-----------------------------------
xi.reives.onMobSpawn = function(mob)
    local zoneID   = mob:getZoneID()
    local reiveNum = xi.reives.findReiveNumByObstacle(zoneID, mob:getID())

    if reiveNum then
        xi.reives.enableReive(zoneID, reiveNum)
        markMob(mob, reiveNum, false)
    end
end

-----------------------------------
-- Added to a reive obstacle's onMobDeath script. Handles disabling of reives.
-----------------------------------
xi.reives.onMobDeath = function(mob)
    -- Find the reive number based on the mob ID (which is an obstacle ID)
    local zoneID   = mob:getZoneID()
    local reiveNum = xi.reives.findReiveNumByObstacle(zoneID, mob:getID())

    if reiveNum and xi.reives.checkObjectiveStatus(zoneID, reiveNum) then
        xi.reives.disableReive(zoneID, reiveNum)
    end
end

-----------------------------------
-- Set up the initial enableReive and the join areas on zone start up.
-----------------------------------
xi.reives.setupZone = function(zone)
    local zoneID = zone:getID()

    for reiveNum, _ in ipairs(xi.reives.zoneData[zoneID].reive) do
        local area = xi.reives.getArea(zoneID, reiveNum)
        if area then
            zone:registerCylindricalTriggerArea(triggerAreaBase + reiveNum, area.x, area.z, area.radius)
        end
    end

    if xi.settings.main.ENABLE_SOA == 1 then -- If SOA is enabled, spawn the zone's reives on zone initialize.
        for reiveNum, _ in ipairs(xi.reives.zoneData[zoneID].reive) do
            xi.reives.enableReive(zoneID, reiveNum)
        end
    end
end

-----------------------------------
-- Called from the zone's onTriggerAreaEnter: a player who walks into a running reive's area joins it.
-----------------------------------
xi.reives.onTriggerAreaEnter = function(player, triggerArea)
    local reiveNum = triggerArea:getTriggerAreaID() - triggerAreaBase
    local _, reiveData = getReiveData(player:getZoneID(), reiveNum)

    if reiveData then
        xi.reives.join(player, reiveNum)
    end
end

-----------------------------------
-- Joins a player to a running reive (retail: on entering its area, before engaging anything).
-- The Reive Mark effect script gives the mark to the player's pet and trusts and plays the reive music.
-----------------------------------
xi.reives.join = function(player, reiveNum)
    local zoneID = player:getZoneID()

    if
        not xi.reives.isActive(zoneID, reiveNum) or
        player:isDead() or
        player:countEffectWithFlag(xi.effectFlag.CONFRONTATION) > 0
    then
        return false
    end

    -- Retail sends the two messages first, then the mark and the music.
    local text = zones[zoneID].text
    player:messageSpecial(text.REIVE_JOINED, xi.reives.TYPE_COLONIZATION)
    player:messageSpecial(text.ALTER_EGOS_NO_ENMITY)
    player:addStatusEffect(xi.effect.REIVE_MARK, { power = reiveNum, subPower = xi.reives.GATE_ID, origin = player })

    return true
end

-----------------------------------
-- xi.reives.enableReive = function(zoneID, reiveNum)
-- Contains functions used to start a reive.
-- zoneID:   Which zone this reive is located in (Data stored in globals/colonization_reive_data.lua)
-- reiveNum: Reive number passed from mob's onMobSpawn script using the xi.reives.onMobSpawn helper function.
-----------------------------------
xi.reives.enableReive = function(zoneID, reiveNum)
    local zoneData, reiveData = getReiveData(zoneID, reiveNum)
    if not reiveData then
        return
    end

    local reiveObjRespawnTime = 0
    local reiveMobRespawnTime = zoneData.reiveMobRespawnTime
    local wasActive           = xi.reives.isActive(zoneID, reiveNum)

    setActive(zoneID, reiveNum, true)

    -- Handle mobs
    for _, entryId in pairs(reiveData.mob) do
        local mob = GetMobByID(entryId)
        if mob then
            -- A defender that respawns during the reive gets its gate id and behaviour again.
            mob:addListener('SPAWN', 'REIVE_DEFENDER_SPAWN', function(mobArg)
                if xi.reives.isActive(mobArg:getZoneID(), reiveNum) then
                    markMob(mobArg, reiveNum, true)
                end
            end)

            if not mob:isSpawned() then
                SpawnMob(entryId)  -- Spawn the reive defenders
                -- TODO: Set name flags (sword)
            else
                markMob(mob, reiveNum, true)
            end

            mob:setRespawnTime(reiveMobRespawnTime)  -- Set respawn time of the reive defenders
        end
    end

    -- Handle obstacles
    for _, entryId in pairs(reiveData.obstacles) do
        local mob = GetMobByID(entryId)
        if mob then
            if not mob:isAlive() then
                SpawnMob(entryId)  -- Spawn the reive obstacles
            end

            markMob(mob, reiveNum, false)
            mob:setAutoAttackEnabled(false)         -- Obstacles do not auto attack.
            mob:setMobAbilityEnabled(false)         -- Obstacles should not use mobskills.
            mob:setMobMod(xi.mobMod.NO_MOVE, 1)     -- Obstacles do not move.
            mob:setMobMod(xi.mobMod.NO_REST, 1)     -- Obstacles do not recover HP when not in combat.
            mob:setRespawnTime(reiveObjRespawnTime) -- Set the respawn time of obstacles to 0 while reive is active.
            -- TODO: Handle mob damage reduction based on keyitems the player has or doesn't have.
        end
    end

    -- Handle collision objects
    for _, entryId in pairs(reiveData.collision) do
        local npc = GetNPCByID(entryId)
        if npc then
            npc:setAnimation(xi.animation.CLOSE_DOOR)  -- Close the collision blocker
        end
    end

    -- Players already standing in the area when the reive starts join now: the trigger area fired for them before.
    local area = xi.reives.getArea(zoneID, reiveNum)
    local zone = GetZone(zoneID)
    if not wasActive and area and zone then
        for _, player in pairs(zone:getPlayers()) do
            local dx = player:getXPos() - area.x
            local dz = player:getZPos() - area.z
            if dx * dx + dz * dz <= area.radius * area.radius then
                xi.reives.join(player, reiveNum)
            end
        end
    end

    -- TODO: Handle announcement message when a reive spawns.
    -- Not built: straying from the reive (7178-7181), the discharge countdown and the lockout (7183).
    -- No retail capture settles their distances and times.
end

-----------------------------------
-- xi.reives.disableReive = function(ID, reiveNum, respawnTime)
-- Contains functions to end a reive.
-- zoneID      : Zone the reive is located in.
-- reiveNum    : Reive number defined.
-----------------------------------
xi.reives.disableReive = function(zoneID, reiveNum)
    local zoneData, reiveData = getReiveData(zoneID, reiveNum)
    if not reiveData or not xi.reives.isActive(zoneID, reiveNum) then
        return
    end

    setActive(zoneID, reiveNum, false)

    local reiveObjRespawnTime = zoneData.reiveObjRespawnTime

    -- Defenders: status 2 (despawn) at once, their HP unchanged, and they fade out 8.4 s later.
    for _, entryId in pairs(reiveData.mob) do
        local mob = GetMobByID(entryId)
        if mob then
            mob:setRespawnTime(0) -- No respawn until the reive begins again.
            mob:removeListener('REIVE_DEFENDER_SPAWN')

            if mob:isAlive() then
                mob:setMobMod(xi.mobMod.NO_AGGRO, 1)
                mob:setMobMod(xi.mobMod.NO_LINK, 1)
                mob:disengage()
                mob:setUntargetable(true)
                mob:setAnimation(xi.animation.DESPAWN)
                mob:timer(defenderDespawnDelay, function(mobArg)
                    mobArg:setUntargetable(false)
                    if mobArg:isSpawned() then
                        DespawnMob(mobArg:getID())
                    end
                end)
            end
        end
    end

    -- Obstacles: all defeated; they fade out as any defeated mob does and come back for the next reive.
    for _, entryId in pairs(reiveData.obstacles) do
        local mob = GetMobByID(entryId)
        if mob then
            mob:setRespawnTime(reiveObjRespawnTime) -- Set the time for the next reive spawn
        end
    end

    -- Participants: everyone in the zone who holds this reive's mark. Retail's order: points, bayld, item,
    -- the mark wearing off, victory.
    local zone  = GetZone(zoneID)
    local text  = zones[zoneID].text
    local items = zoneData.rewardItems or {}
    local bayld = xi.reives.REWARD_BAYLD * xi.settings.main.BAYLD_RATE

    for _, player in pairs(zone and zone:getPlayers() or {}) do
        local mark = player:getStatusEffect(xi.effect.REIVE_MARK)
        if mark and mark:getPower() == reiveNum then
            player:addExp(xi.reives.REWARD_POINTS) -- Sends 'gains <number> limit points' (371) or the experience message.
            player:addCurrency('bayld', bayld)
            player:messageSpecial(text.REIVE_BAYLD_OBTAINED, bayld)

            if #items > 0 then
                local itemId = items[math.random(1, #items)]
                if player:getFreeSlotsCount() > 0 and player:addItem(itemId) then
                    player:messageSpecial(text.ITEM_OBTAINED, itemId)
                else
                    player:messageSpecial(text.ITEM_CANNOT_BE_OBTAINED, itemId)
                end
            end

            player:delStatusEffect(xi.effect.REIVE_MARK) -- Sends '<status> effect wears off' (206).
            player:messageSpecial(text.REIVE_VICTORIOUS, xi.reives.TYPE_COLONIZATION)
        end
    end

    -- Collision objects: the first opens with the music's return, the others 6.6 s after the defeat.
    for i, entryId in ipairs(reiveData.collision) do
        local npc = GetNPCByID(entryId)
        if npc then
            local delay = (i == 1 and #reiveData.collision > 1) and firstDoorDelay or otherDoorDelay
            npc:timer(delay, function(npcArg)
                if not xi.reives.isActive(zoneID, reiveNum) then
                    npcArg:setAnimation(xi.animation.OPEN_DOOR) -- Open the collision blocker until the next reive spawns
                end
            end)
        end
    end
end

-----------------------------------
-- Reive Mark effect hooks (scripts/effects/reive_mark.lua): the player's trusts and the music.
-----------------------------------
local function forEachOwnTrust(player, func)
    local members = player:getPartyWithTrusts()
    if not members then
        return
    end

    for _, member in pairs(members) do
        if member:isTrust() then
            local master = member:getMaster()
            if master and master:getID() == player:getID() then
                func(member)
            end
        end
    end
end

xi.reives.onMarkGain = function(target, effect)
    if not target:isPC() then
        return
    end

    forEachOwnTrust(target, function(trust)
        if not trust:hasStatusEffect(xi.effect.REIVE_MARK) then
            trust:copyStatusEffect(effect)
        end
    end)

    for slot = xi.musicSlot.ZONE_DAY, xi.musicSlot.COMBAT_PARTY do
        target:changeMusic(slot, xi.reives.MUSIC)
    end
end

xi.reives.onMarkLose = function(target, effect)
    if not target:isPC() then
        return
    end

    forEachOwnTrust(target, function(trust)
        trust:delStatusEffect(xi.effect.REIVE_MARK)
    end)

    target:timer(musicRestoreDelay, function(player)
        local zone = player:getZone()
        if zone and not player:hasStatusEffect(xi.effect.REIVE_MARK) then
            player:changeMusic(xi.musicSlot.ZONE_DAY, zone:getBackgroundMusicDay())
            player:changeMusic(xi.musicSlot.ZONE_NIGHT, zone:getBackgroundMusicNight())
            player:changeMusic(xi.musicSlot.COMBAT_SOLO, zone:getSoloBattleMusic())
            player:changeMusic(xi.musicSlot.COMBAT_PARTY, zone:getPartyBattleMusic())
        end
    end)
end

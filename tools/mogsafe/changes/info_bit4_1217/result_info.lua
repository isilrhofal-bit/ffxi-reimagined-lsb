-----------------------------------
-- Runs the real scripts of Jump, High Jump, Spirit Jump, Soul Jump and Last Stand under luajit,
-- without the map server or the database, and prints the result.info that each one leaves on
-- its target's result, once with every hit landing and once with every hit missing:
--   <action id> <hit or miss> <info>
--
-- The map server adds the target and its first result to the action before it calls these
-- functions (src/map/entities/char_entity.cpp, CCharEntity::OnAbility and OnWeaponSkillFinished;
-- src/map/entities/trust_entity.cpp for a trust's weapon skill), and action:info() ORs the value
-- into that first result (src/map/lua/lua_action.cpp, CLuaAction::info), which
-- src/map/packets/s2c/0x028_battle2.cpp packs as the 5-bit result.info. The stand-in action
-- below does the same OR. action:recordDamage() ORs in Defeated and CriticalHit
-- (src/map/action/action.cpp), which this stand-in leaves out: the test reads value 4 only.
--
-- The damage functions (xi.weaponskills.doPhysicalWeaponskill, doRangedWeaponskill) are
-- stand-ins that return the hit count of the run, so that the scripts take their hit or miss
-- branch. Everything else the scripts read (mods, merits, status effects) answers 0 or false.
--
--   luajit tools/mogsafe/changes/info_bit4_1217/result_info.lua
-- test_info_bit4.py runs it from the repository root.
-----------------------------------

-- A table that answers every missing key with another such table, for the enums and globals the
-- scripts read but whose values decide nothing here (xi.mod, xi.merit, xi.msg, xi.settings).
local function anything()
    return setmetatable({}, {
        __index = function(t, key)
            local value = anything()
            rawset(t, key, value)
            return value
        end,

        __call = function()
            return anything()
        end,
    })
end

xi = anything()
dofile('scripts/enum/action.lua')
dofile('scripts/enum/job_ability.lua')

-- The scripts' own requires load the real damage code, which needs the server; the stand-ins
-- below replace it.
require = function()
end

local hits = 0

xi.weaponskills = {}
xi.weaponskills.doPhysicalWeaponskill = function()
    return 100 * hits, false, hits, 0
end

xi.weaponskills.doRangedWeaponskill = function()
    return 100 * hits, false, hits, 0
end

local targetId = 17000001

local function newEntity(id)
    local overrides =
    {
        getID               = function()
            return id
        end,

        hasStatusEffect     = function()
            return false
        end,

        getPet              = function()
            return nil
        end,

        getTrickAttackChar  = function()
            return nil
        end,

        isMob               = function()
            return true
        end,
    }

    return setmetatable({}, {
        __index = function(t, key)
            return overrides[key] or function()
                return 0
            end
        end,
    })
end

local function newAction()
    local results = { [targetId] = 0 }

    local action = setmetatable({}, {
        __index = function(t, key)
            return function()
            end
        end,
    })

    action.info = function(self, targetId, value)
        results[targetId] = bit.bor(results[targetId], value)
    end

    return action, results
end

dofile('scripts/globals/job_utils/dragoon.lua')
local lastStand = dofile('scripts/actions/weaponskills/last_stand.lua')

local runs =
{
    { xi.jobAbility.JUMP, xi.job_utils.dragoon.useJump },
    { xi.jobAbility.HIGH_JUMP, xi.job_utils.dragoon.useHighJump },
    { xi.jobAbility.SPIRIT_JUMP, xi.job_utils.dragoon.useSpiritJump },
    { xi.jobAbility.SOUL_JUMP, xi.job_utils.dragoon.useSoulJump },
}

-- Last Stand's weapon skill id, the action id of its category-3 results in retail.
local lastStandId = 221

for _, landed in ipairs({ 1, 0 }) do
    hits = landed
    local outcome = landed > 0 and 'hit' or 'miss'

    for _, run in ipairs(runs) do
        local abilityId = run[1]
        local ability   =
        {
            getID = function()
                return abilityId
            end,
        }

        local action, results = newAction()

        run[2](newEntity(1), newEntity(targetId), ability, action)
        print(string.format('%d\t%s\t%d', abilityId, outcome, results[targetId]))
    end

    local action, results = newAction()
    lastStand.onUseWeaponSkill(newEntity(1), newEntity(targetId), lastStandId, 1000, true, action, nil)
    print(string.format('%d\t%s\t%d', lastStandId, outcome, results[targetId]))
end

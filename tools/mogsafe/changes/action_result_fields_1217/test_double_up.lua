-----------------------------------
-- Double-Up's result.info, without the map server or the database.
--
-- Run from the repository root:
--   luajit tools/mogsafe/changes/action_result_fields_1217/test_double_up.lua
--
-- Loads the real scripts/globals/job_utils/corsair.lua with stand-ins for the core and runs
-- xi.job_utils.corsair.useDoubleUp for every previous total and die face. Retail sends the
-- die's face in the COR's result.info, a bust (message 426) included: after a total of 9 a
-- bust shows 3, 4, 5 or 6 (snapshots/bust_info.json), never 12 minus the total.
-----------------------------------

-- Any xi.* name the script reads at load time is a distinct table, so table keys stay distinct.
local function names()
    return setmetatable({}, {
        __index = function(t, key)
            local value = names()
            rawset(t, key, value)
            return value
        end,
    })
end

xi = names()
xi.job_utils = {}

function require()
end

local nextFace = 1
math.randomInt = function(low, high)
    assert(low == 1 and high == 6, string.format('unexpected randomInt(%d, %d)', low, high))
    return nextFace
end

function GetAbility()
    return nil -- stop after the COR's own result: applyRoll is not under test
end

dofile('scripts/globals/job_utils/corsair.lua')

xi.job_utils.corsair.checkForJobBonus = function()
end

local function effect(fields)
    return {
        getSubPower = function()
            return fields.subPower
        end,

        getTier = function()
            return fields.tier
        end,

        getSourceTypeParam = function()
            return fields.source
        end,
    }
end

local function doubleUp(previousTotal, face)
    local rollEffect = effect({ subPower = previousTotal })
    local duEffect   = effect({ subPower = 'roll effect', tier = 0, source = 98 })
    local vars       = {}
    local info       = {}
    local caster     =
    {
        getID = function()
            return 1000
        end,

        getStatusEffect = function(_, id)
            if id == xi.effect.DOUBLE_UP_CHANCE then
                return duEffect
            elseif id == 'roll effect' then
                return rollEffect
            end

            return nil
        end,

        setLocalVar = function(_, name, value)
            vars[name] = value
        end,

        getLocalVar = function(_, name)
            return vars[name] or 0
        end,

        delStatusEffect = function()
        end,

        delStatusEffectSilent = function()
        end,

        resetRecast = function()
        end,
    }
    local action =
    {
        info = function(_, id, value)
            info[id] = value
        end,
    }

    nextFace = face
    xi.job_utils.corsair.useDoubleUp(caster, caster, nil, action)

    return info[1000], vars.corsairRollTotal
end

local failures = 0
local checks   = 0
for previousTotal = 1, 10 do
    for face = 1, 6 do
        local info, total = doubleUp(previousTotal, face)
        local wantTotal   = math.min(previousTotal + face, 12)
        checks = checks + 1
        if info ~= face or total ~= wantTotal then
            failures = failures + 1
            print(string.format('total %d, face %d: info %s (want %d), new total %s (want %d)',
                previousTotal, face, tostring(info), face, tostring(total), wantTotal))
        end
    end
end

print(string.format('%d checks, %d failures', checks, failures))
os.exit(failures == 0 and 0 or 1)

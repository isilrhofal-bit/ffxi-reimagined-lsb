-----------------------------------
-- Runs the real mob skill scripts named on the command line under luajit, without the map
-- server or the database, and prints what each one does, one line per fact:
--   <script> <fact> <value...>
--
-- The damage helpers of scripts/globals/mobskills.lua are stand-ins that record the params the
-- script hands them and land 100 damage, so that each script takes its branch that applies
-- added effects; xi.mobskills.mobStatusEffectMove records the effect, power and duration.
-- xi.effect, xi.element, xi.damageType, xi.attackType and xi.mobskills.shadowBehavior answer
-- with the name asked for (xi.effect.BURN is 'BURN'); test_blue_learn.py turns status names
-- into ids with data/status_effects.yaml.
--
--   luajit tools/mogsafe/changes/blue_learn_1217/mobskill_effects.lua <script.lua>...
-- test_blue_learn.py runs it from the repository root.
-----------------------------------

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

local function names()
    return setmetatable({}, {
        __index = function(t, key)
            return key
        end,
    })
end

xi                = anything()
xi.effect         = names()
xi.element        = names()
xi.damageType     = names()
xi.attackType     = names()
xi.mobskills      = {}
xi.mobskills.shadowBehavior = names()

require = function()
end

local script = ''

local function out(...)
    local parts = { script }
    for _, v in ipairs({ ... }) do
        table.insert(parts, tostring(v))
    end

    print(table.concat(parts, ' '))
end

local function damage(kind, params)
    out('kind', kind)
    out('element', params.element)
    out('attackType', params.attackType)
    out('damageType', params.damageType)
    out('numHits', params.numHits or 1)
    return { damage = 100, attackType = params.attackType, damageType = params.damageType }
end

xi.mobskills.mobMagicalMove = function(mob, target, skill, action, params)
    return damage('magical', params)
end

xi.mobskills.mobPhysicalMove = function(mob, target, skill, action, params)
    return damage('physical', params)
end

xi.mobskills.processDamage = function()
    return true
end

xi.mobskills.mobStatusEffectMove = function(mob, target, effect, power, tick, duration)
    out('addedEffect', effect, power, tick, duration)
    return 0
end

local mob = anything()
mob.getMainLvl = function()
    return 99
end

mob.getWeaponDmg = function()
    return 100
end

local target = anything()
target.takeDamage = function()
end

for _, path in ipairs(arg) do
    script = path:match('([^/]+)%.lua$')
    local object = dofile(path)
    out('check', object.onMobSkillCheck(target, mob, anything()))
    out('returned', object.onMobWeaponSkill(mob, target, anything(), anything()))
end

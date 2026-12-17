-----------------------------------
-- Runs the real blue magic scripts named on the command line under luajit, without the map
-- server or the database, and prints what each one does with its target, one line per fact:
--   <script> <fact> <value...>
--
-- The damage, enfeebling, curing and draining helpers of scripts/globals/bluemagic.lua are
-- stand-ins that record the params the script hands them: physical damage lands every hit, and
-- magical damage deals 100, so that each script takes its branch that applies added effects.
-- xi.effect, xi.damageType, xi.attackType, xi.skillchainType and xi.ecosystem answer with the
-- name asked for (xi.effect.PARALYSIS is 'PARALYSIS'); test_blue_spells.py turns status names
-- into ids with data/status_effects.yaml.
--
--   luajit tools/mogsafe/changes/blue_spells_1217/spell_effects.lua <script.lua>...
-- test_blue_spells.py runs it from the repository root.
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
xi.damageType     = names()
xi.attackType     = names()
xi.skillchainType = names()
xi.ecosystem      = names()

require = function()
end

utils =
{
    clamp = function(value, low, high)
        return math.max(low, math.min(high, value))
    end,
}

-- Blistering Roar draws its duration from math.randomInt (an LSB addition); the largest is enough here.
math.randomInt = function(low, high)
    return high
end

local script = ''

local function out(...)
    local parts = { script }
    for _, v in ipairs({ ... }) do
        table.insert(parts, tostring(v))
    end

    print(table.concat(parts, ' '))
end

local function damageParams(kind, params)
    out('kind', kind)
    out('attackType', params.attackType)
    out('damageType', params.damageType)
    out('ecosystem', params.ecosystem)
    if kind == 'physical' then
        out('numHits', params.numHits)
        out('skillchain', params.skillchainType or 'NONE', params.skillchainType2 or 'NONE')
    end
end

xi.spells = {}
xi.spells.blue = {}
xi.spells.blue.tpMod = names()

xi.spells.blue.getDefaultParams = function()
    return { numHits = 1, hasAzureLore = false, hasChainAffinity = false, hitsLanded = 0 }
end

xi.spells.blue.calculatefTP = function()
    return 1
end

xi.spells.blue.calculateDurationWithDiffusion = function(caster, duration)
    return duration
end

xi.spells.blue.usePhysicalSpell = function(caster, target, spell, params)
    damageParams('physical', params)
    params.hitsLanded = params.numHits
    return 100
end

xi.spells.blue.useMagicalSpell = function(caster, target, spell, params)
    damageParams('magical', params)
    return 100
end

xi.spells.blue.applyBlueAdditionalEffect = function(caster, target, params, effectTable)
    for _, entry in ipairs(effectTable) do
        out('addedEffect', entry[1], entry[4])
    end
end

xi.spells.blue.useEnfeeblingSpell = function(caster, target, spell, params)
    out('kind', 'enfeebling')
    out('enfeeble', params.effect, params.duration)
    return params.effect
end

xi.spells.blue.useCuringSpell = function()
    out('kind', 'curing')
    return 0
end

xi.spells.blue.useBreathSpell = function(caster, target, spell, params)
    out('kind', 'breath')
    out('attackType', params.attackType)
    out('damageType', params.damageType)
    return 100
end

xi.spells.blue.useDrainSpell = function(caster, target, spell, params)
    out('kind', 'draining')
    out('attackType', params.attackType)
    out('damageType', params.damageType)
    return 100
end

xi.combat = anything()
xi.combat.magicHitRate.calculateResistRate = function()
    return 1
end

local function newEntity(id, role)
    local entity = {}
    entity.getID = function()
        return id
    end

    entity.hasStatusEffect = function()
        return false
    end

    entity.isUndead = function()
        return false
    end

    entity.addStatusEffect = function(self, effect, opts)
        out('status', effect, opts.duration)
        return true
    end

    entity.dispelStatusEffect = function()
        out('dispel', role)
    end

    entity.eraseAllStatusEffect = function()
        out('eraseAll', role)
    end

    entity.eraseStatusEffect = function()
        out('erase', role)
        return 'ERASED'
    end

    entity.stealStatusEffect = function()
        out('steal', role)
    end

    -- A player target with TP, so a TP reduction and Mortal Ray's Doom are reached.
    entity.isMob = function()
        return false
    end

    entity.getTP = function()
        return 1000
    end

    entity.setTP = function(self, value)
        out('setTP', role, value)
    end

    entity.delTP = function(self, value)
        out('delTP', role, value)
    end

    entity.setHP = function(self, value)
        out('setHP', role, value)
    end

    entity.addHP = function(self, value)
        out('addHP', role, value)
    end

    return setmetatable(entity, {
        __index = function()
            return function()
                return 0
            end
        end,
    })
end

local caster = newEntity(1, 'caster')
local target = newEntity(2, 'target')
local spell  = setmetatable({
    getPrimaryTargetID = function()
        return 2
    end,
}, {
    __index = function()
        return function()
            return 0
        end
    end,
})

for _, path in ipairs(arg) do
    script = path:match('([^/]+)%.lua$')
    local spellObject = dofile(path)
    out('returned', spellObject.onSpellCast(caster, target, spell, anything()))
end

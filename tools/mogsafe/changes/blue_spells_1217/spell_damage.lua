-----------------------------------
-- Runs blue magic spell scripts with the real scripts/globals/bluemagic.lua under luajit, without
-- the map server or the database, and prints what each one does:
--   <script> amount <damage or drain>
--   <script> status <effect> <duration>    an effect it gives its target
--   <script> erased caster                 the caster's erasable effects removed
--   <script> removed <effect>              an effect removed from the caster
--   <script> setHP|addHP <amount>          the caster's HP set or raised
--   <script> delTP|setTP <amount>          the target's TP lowered or set
--   <script> msg <message>                 the message the spell set (xi.msg.basic name)
--
-- The caster is a level 99 blue mage with LSB's level 99 blue magic skill (424, rank A+) and 100
-- in every stat, at 0 TP, against a target with 100 in every stat. Everything bluemagic.lua asks
-- of the rest of LSB that depends on gear, resistances, day, weather or chance is neutral here:
-- no resist (rate 1, or the RESIST environment variable), no magic attack or defense bonus, no SDT, a pDIF of 1, every hit lands and
-- none is critical. The environment can change the case: HIT_RATE (physical hit rate, 1),
-- TARGET_HP (99999), TARGET_TP (0) and TARGET_MOB (1: the target is a monster, else a player). The amounts are therefore those of an ungeared caster, the floor of what a
-- player deals; test_blue_spells.py compares them with the retail amounts players dealt.
--
--   luajit tools/mogsafe/changes/blue_spells_1217/spell_damage.lua <script.lua> <spell id> <element>...
-- (element as spell_list's @ELEMENT_ number). test_blue_spells.py runs it from the repository root.
-----------------------------------

local skillLevel = 424
local statValue  = 100
local resistRate = tonumber(os.getenv('RESIST') or '1')
local hitRate    = tonumber(os.getenv('HIT_RATE') or '1')
local targetHP   = tonumber(os.getenv('TARGET_HP') or '99999')
local targetTP   = tonumber(os.getenv('TARGET_TP') or '0')
local targetMob  = (os.getenv('TARGET_MOB') or '1') == '1'
local script = ''

local function names()
    return setmetatable({}, {
        __index = function(t, key)
            return key
        end,
    })
end

local function constant(value)
    return function()
        return value
    end
end

local function returning(table, value)
    return setmetatable(table or {}, {
        __index = function()
            return constant(value)
        end,
    })
end

local function passThrough(_, amount)
    return amount
end

require = function()
end

math.randomFloat = function(low, high)
    return (low + high) / 2
end

math.randomInt = function(low, high)
    return high
end

utils =
{
    clamp = function(value, low, high)
        return math.max(low, math.min(high, value))
    end,

    handlePhalanx    = passThrough,
    handleStoneskin  = passThrough,
    handleOneForAll  = passThrough,
}

xi                 = {}
xi.settings        = { main = { BLUE_POWER = 1 } }
xi.mod             = names()
xi.skill           = names()
xi.effect          = names()
xi.merit           = names()
xi.ecosystem       = names()
xi.attackType      = names()
-- useDrainSpell adds the spell's element to ELEMENTAL.
xi.damageType      = setmetatable({ ELEMENTAL = 0 }, {
    __index = function(t, key)
        return key
    end,
})
xi.msg             = { basic = names() }
xi.slot            = names()
xi.attackAnimation = names()
xi.effectFlag      = names()
xi.roeTrigger      = names()
xi.skillchainType  = names()
xi.action          = { resolution = names() }
xi.magic           = { spell = names() }
xi.element         = { NONE = 0 }

xi.combat =
{
    damage            = returning({ souleaterAddition = constant(0) }, 1),
    physical          = returning({
        isParried                   = constant(false),
        isGuarded                   = constant(false),
        isBlocked                   = constant(false),
        calculateSwingCriticalRate  = constant(0.05),
    }, 1),
    physicalHitRate   = { getPhysicalHitRate = constant(hitRate), checkAnticipated = constant(false) },
    magicHitRate      = { calculateResistRate = constant(resistRate) },
    magicBurst        = { getMagicBurstTier = constant(0) },
    tp                = { calculateTPGainOnMagicalDamage = constant(0) },
}

xi.spells    = { damage = returning({}, 1) }
xi.data      = { levelCorrection = { isLevelCorrectedZone = constant(false) }, statusEffect = returning({}, false) }
xi.automaton = { handleEqualizer = passThrough }
xi.mobskills =
{
    shadowBehavior          = names(),
    handleShadowConsumption = constant(false),

    defaultHitInfo = function(hitNumber)
        return { hitNumber = hitNumber, hitLanded = false, hitDamage = 0 }
    end,

    tallyHitResults = function(hits)
        local total, landed = 0, 0
        for _, hit in ipairs(hits) do
            if hit.hitLanded then
                total  = total + hit.hitDamage
                landed = landed + 1
            end
        end

        return total, landed, 0, 0, 0, 0, false
    end,
}

dofile('scripts/globals/bluemagic.lua')

-- Added effects do not change the amount; spell_effects.lua checks them.
xi.spells.blue.applyBlueAdditionalEffect = function()
end

local function newEntity(id, overrides)
    local entity =
    {
        getID           = constant(id),
        getMainLvl      = constant(99),
        getSkillLevel   = constant(skillLevel),
        getStat         = constant(statValue),
        getHP           = constant(99999),
        getMP           = constant(9999),
        getMaxHP        = constant(99999),
        getTP           = constant(0),
        hasStatusEffect = constant(false),
        getStatusEffect = constant(nil),
        isUndead        = constant(false),
        isPC            = constant(false),
        checkDamageCap  = passThrough,

        handleSevereDamage = passThrough,
    }

    for key, value in pairs(overrides or {}) do
        entity[key] = value
    end

    return returning(entity, 0)
end

local caster = newEntity(1, {
    setHP = function(self, amount)
        print(string.format('%s setHP %s', script, tostring(amount)))
    end,

    addHP = function(self, amount)
        print(string.format('%s addHP %s', script, tostring(amount)))
    end,

    eraseAllStatusEffect = function()
        print(string.format('%s erased caster', script))
    end,

    delStatusEffect = function(self, effect)
        print(string.format('%s removed %s', script, effect))
    end,
})

local target = newEntity(2, {
    getHP = constant(targetHP),
    getTP = constant(targetTP),
    isMob = constant(targetMob),
    isPC  = constant(not targetMob),

    delTP = function(self, amount)
        print(string.format('%s delTP %s', script, tostring(amount)))
    end,

    setTP = function(self, amount)
        print(string.format('%s setTP %s', script, tostring(amount)))
    end,

    addStatusEffect = function(self, effect, opts)
        print(string.format('%s status %s %s', script, effect, tostring(opts.duration)))
        if opts.subType then
            print(string.format('%s subType %s', script, tostring(opts.subType)))
        end

        return true
    end,
})
local action = returning({ getPrimaryTargetID = constant(2) }, nil)

local i = 1
while arg[i] do
    local path, spellId, element = arg[i], tonumber(arg[i + 1]), tonumber(arg[i + 2])
    local spell = returning({
        getID                = constant(spellId),
        getElement           = constant(element),
        getSpellGroup        = constant(3),
        getMagicBurstMessage = constant(252),
        getPrimaryTargetID   = constant(2),

        setMsg = function(self, message)
            print(string.format('%s msg %s', script, tostring(message)))
        end,
    }, nil)

    script = path:match('([^/]+)%.lua$')
    local amount = dofile(path).onSpellCast(caster, target, spell, action)
    print(string.format('%s amount %s', script, tostring(amount)))
    i = i + 3
end

-----------------------------------
-- Runs the real spell scripts named on the command line under luajit, with the real
-- scripts/enum/magic.lua and scripts/globals/spells/enhancing_song.lua, without the map server
-- or the database, and prints what each one gives its target, one line per fact:
--   <script> song <effect> <power> <duration> <element> <tier>
--   <script> status <effect> <power> <duration>
--   <script> message <id>
--   <script> returned <effect>
--
-- The caster is a player with singing, dark magic and instrument skill 400, no gear, merits,
-- job points or status effects. xi.effect, xi.mod, xi.merit, xi.jp, xi.skill, xi.slot and
-- xi.msg.basic answer with the name asked for (xi.effect.CAROL is 'CAROL'); xi.element too,
-- as a value that a number can be added to, since a song adds AUGMENT_SONG_STAT to it.
--
--   luajit tools/mogsafe/changes/blue_learn_1217/spell_scripts.lua <script.lua>...
-- test_blue_learn.py runs it from the repository root.
-----------------------------------

local function names()
    return setmetatable({}, {
        __index = function(t, key)
            return key
        end,
    })
end

local elementMeta = {}
elementMeta.__add = function(a, b)
    return getmetatable(a) == elementMeta and a or b
end

elementMeta.__tostring = function(e)
    return e.name
end

xi           = {}
xi.effect    = names()
xi.mod       = names()
xi.merit     = names()
xi.jp        = names()
xi.skill     = names()
xi.slot      = names()
xi.msg       = { basic = names() }
xi.element   = setmetatable({}, {
    __index = function(t, key)
        local value = setmetatable({ name = key }, elementMeta)
        rawset(t, key, value)
        return value
    end,
})

require = function()
end

dofile('scripts/enum/magic.lua')
dofile('scripts/globals/spells/enhancing_song.lua')

local script = ''

local function out(...)
    local parts = { script }
    for _, v in ipairs({ ... }) do
        table.insert(parts, tostring(v))
    end

    print(table.concat(parts, ' '))
end

local caster = {}
caster.getMod = function()
    return 0
end

caster.getSkillLevel = function()
    return 400
end

caster.isPC = function()
    return true
end

caster.getWeaponSkillType = function()
    return 0
end

caster.hasStatusEffect = function()
    return false
end

caster.getStatusEffect = function()
    return nil
end

caster.getMerit = function()
    return 0
end

caster.getJobPointLevel = function()
    return 0
end

caster.getID = function()
    return 1
end

local target = {}
for k, v in pairs(caster) do
    target[k] = v
end

target.addBardSong = function(self, source, effect, power, paramFour, duration, sourceId, subEffect, tier)
    out('song', effect, power, duration, subEffect, tier)
    return true
end

target.addStatusEffect = function(self, effect, opts)
    out('status', effect, opts.power, opts.duration)
    return true
end

for _, path in ipairs(arg) do
    script = path:match('([^/]+)%.lua$')
    local id = xi.magic.spell[string.upper(script)]
    local spell = {}
    spell.getID = function()
        return id
    end

    spell.setMsg = function(self, msg)
        out('message', msg)
    end

    local object = dofile(path)
    out('check', object.onMagicCastingCheck(caster, target, spell))
    out('returned', object.onSpellCast(caster, target, spell))
end

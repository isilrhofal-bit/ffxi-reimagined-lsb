-----------------------------------
-- Spell: Harden Shell
-- Enhances defense.
-- Spell cost: 20 MP
-- Monster Type: Lizard
-- Spell Type: Magical
-- Blue Magic Points: 0
-- Level: 95
-- Casting Time: 1.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 230, value 93, Defense Boost (a monster's cast, snapshots/results_left.json, https://lens.sruon.dev/c/4OW1DtK7JoFt#packet=100869).
-- Power and duration: no retail evidence, LSB convention (mobskills/harden_shell.lua, 33, its longest duration).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power    = 33
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 180)

    if not target:addStatusEffect(xi.effect.DEFENSE_BOOST, { power = power, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.DEFENSE_BOOST
end

return spellObject

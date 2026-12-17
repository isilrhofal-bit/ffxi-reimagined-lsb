-----------------------------------
-- Spell: Magic Barrier
-- Grants a Magic Shield effect.
-- Spell cost: 29 MP
-- Monster Type: Demon
-- Spell Type: Magical
-- Blue Magic Points: 3
-- Level: 82
-- Casting Time: 5 seconds
-- Recast Time: 60 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: no capture of this spell.
-- Power and duration: no retail evidence, LSB convention (mobskills/magic_barrier.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power    = 1
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 60)

    if not target:addStatusEffect(xi.effect.MAGIC_SHIELD, { power = power, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.MAGIC_SHIELD
end

return spellObject

-----------------------------------
-- Spell: Natures Meditation
-- Enhances attack.
-- Spell cost: 38 MP
-- Monster Type: Vermin
-- Spell Type: Magical (Fire)
-- Blue Magic Points: 6
-- Level: 99
-- Casting Time: 1 seconds
-- Recast Time: 60 seconds
-----------------------------------
-- MP, cast and recast time, level, element and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: the result gives Attack Boost (message 230, value 91; snapshots/results.json). Power and
-- duration: no retail evidence, LSB convention (triumphant_roar.lua, 15 and 60 s).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 60)

    if not target:addStatusEffect(xi.effect.ATTACK_BOOST, { power = 15, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.ATTACK_BOOST
end

return spellObject

-----------------------------------
-- Spell: Vapor Spray
-- Deals water breath damage to enemies within a fan-shaped area originating from the caster.
-- Spell cost: 172 MP
-- Monster Type: Luminian
-- Spell Type: Breath (Water)
-- Blue Magic Points: 3
-- Level: 96
-- Casting Time: 3 seconds
-- Recast Time: 19 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: no capture of this spell.
-- No retail evidence: hpMod and lvlMod, which are those of radiant_breath.lua (LSB, a conal breath).
-- The ecosystem is the family of LSB's mob skill lists that use the learn-from mob skill.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params      = {}
    params.ecosystem  = xi.ecosystem.LUMINIAN
    params.attackType = xi.attackType.BREATH
    params.damageType = xi.damageType.WATER
    params.hpMod      = 5
    params.lvlMod     = 0.75
    params.isConal    = true

    return xi.spells.blue.useBreathSpell(caster, target, spell, params, action)
end

return spellObject

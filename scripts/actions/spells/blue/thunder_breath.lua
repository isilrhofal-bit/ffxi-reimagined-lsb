-----------------------------------
-- Spell: Thunder Breath
-- Deals thunder breath damage to enemies within a fan-shaped area originating from the caster.
-- Spell cost: 193 MP
-- Monster Type: Dragon
-- Spell Type: Breath (Thunder)
-- Blue Magic Points: 4
-- Level: 97
-- Casting Time: 7 seconds
-- Recast Time: 48 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage messages 2 and 264 (area), no hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/2oAFD_kGlSbr#packet=5554).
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
    params.ecosystem  = xi.ecosystem.DRAGON
    params.attackType = xi.attackType.BREATH
    params.damageType = xi.damageType.THUNDER
    params.hpMod      = 5
    params.lvlMod     = 0.75
    params.isConal    = true

    return xi.spells.blue.useBreathSpell(caster, target, spell, params, action)
end

return spellObject

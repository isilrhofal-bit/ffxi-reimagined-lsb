-----------------------------------
-- Spell: Osmosis
-- Steals an enemy's HP and one beneficial status effect. Ineffective against undead.
-- Spell cost: 47 MP
-- Monster Type: Voragean
-- Spell Type: Magical (Dark)
-- Blue Magic Points: 5
-- Level: 84
-- Casting Time: 6 seconds
-- Recast Time: 56 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 227, 21 HP drained (one result, snapshots/results_left.json, https://lens.sruon.dev/c/LXAAE8L1Jd7t#packet=35892).
-- No retail evidence: the drain amount, LSB convention (blood_drain.lua, dmgMultiplier 3); which effect it steals,
-- LSB convention (mobskills/osmosis.lua, one dispelable effect).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params         = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem     = xi.ecosystem.VORAGEAN
    params.attackType    = xi.attackType.MAGICAL
    params.damageType    = xi.damageType.DARK
    params.dmgMultiplier = 3

    local drained = xi.spells.blue.useDrainSpell(caster, target, spell, params, 0, false, action)

    if drained > 0 then
        caster:stealStatusEffect(target, xi.effectFlag.DISPELABLE)
    end

    return drained
end

return spellObject

-----------------------------------
-- Spell: Blazing Bound
-- Deals fire damage to an enemy.
-- Spell cost: 113 MP
-- Monster Type: Voragean
-- Spell Type: Magical (Fire)
-- Blue Magic Points: 3
-- Level: 80
-- Casting Time: 4 seconds
-- Recast Time: 45 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage message 2, no hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/-1oC7QPr5P39#packet=52686).
-- The help text names no added effect, so none is given (LSB's mob skill gives Burn).
-- No retail evidence: fTP, D multiplier, damage cap and WSC, which are those of rending_deluge.lua
-- (LSB, a level 99 magical spell). The ecosystem is the family of LSB's mob skill lists that use the
-- learn-from mob skill.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params       = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem   = xi.ecosystem.VORAGEAN
    params.attackType  = xi.attackType.MAGICAL
    params.damageType  = xi.damageType.FIRE
    params.dStat       = xi.mod.INT

    local multi = 1.0

    if params.hasAzureLore then
        multi = multi + 1.50
    end

    params.ftp0            = multi
    params.dStatMultiplier = 3.5
    params.baseDamageCap   = 100

    params.str_wsc = 0.2
    params.vit_wsc = 0.2

    local damage = xi.spells.blue.useMagicalSpell(caster, target, spell, params, action)

    return damage
end

return spellObject

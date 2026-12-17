-----------------------------------
-- Spell: Gates of Hades
-- Deals fire damage to enemies within range. Additional effect: "Burn."
-- Spell cost: 156 MP
-- Monster Type: Beast
-- Spell Type: Magical (Fire)
-- Blue Magic Points: 0
-- Level: 97
-- Casting Time: 3.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage messages 2 and 264 (area), no hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30077).
-- No retail evidence: fTP, D multiplier, damage cap and WSC, which are those of rending_deluge.lua
-- (LSB, a level 99 magical spell). The ecosystem is the family of LSB's mob skill lists that use the
-- learn-from mob skill.
-- Burn: the retail help text names it; retail gave it for 91.5 s (one result, cast by a monster, snapshots/effects_left.json,
-- https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30088). Power: LSB convention (mobskills/gates_of_hades.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params       = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem   = xi.ecosystem.BEAST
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

    if damage <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.BURN, 30, 3, 91 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

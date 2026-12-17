-----------------------------------
-- Spell: Retinal Glare
-- Deals light damage to enemies in a fan-shaped area originating from caster. Additional effect: Flash.
-- Spell cost: 26 MP
-- Monster Type: Plantoid
-- Spell Type: Magical (Light)
-- Blue Magic Points: 5
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 45 seconds
-----------------------------------
-- Retail: MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); damage messages 2 and 264 (area), no hit
-- distortion, no knockback (snapshots/results.json).
-- No retail evidence: ecosystem, fTP, D multiplier, damage cap and WSC, which are those of
-- rending_deluge.lua (LSB, the level 99 magical spell that has a script); the ecosystem is the family
-- of LSB's mob skill list that uses the learn-from mob skill, or unclassified where LSB has none.
-- Flash: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (actinic_burst.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params       = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem   = xi.ecosystem.PLANTOID
    params.attackType  = xi.attackType.MAGICAL
    params.damageType  = xi.damageType.LIGHT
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
        [1] = { xi.effect.FLASH, 0, 0, 16 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

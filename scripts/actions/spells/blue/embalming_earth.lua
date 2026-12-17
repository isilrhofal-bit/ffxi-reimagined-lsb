-----------------------------------
-- Spell: Embalming Earth
-- Deals earth damage to enemies within range. Additional effect: Slow.
-- Spell cost: 57 MP
-- Monster Type: Lizard
-- Spell Type: Magical (Earth)
-- Blue Magic Points: 6
-- Level: 99
-- Casting Time: 3 seconds
-- Recast Time: 24 seconds
-----------------------------------
-- Retail: MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); damage messages 2 and 264 (area), no hit
-- distortion, no knockback (snapshots/results.json).
-- No retail evidence: ecosystem, fTP, D multiplier, damage cap and WSC, which are those of
-- rending_deluge.lua (LSB, the level 99 magical spell that has a script); the ecosystem is the family
-- of LSB's mob skill list that uses the learn-from mob skill, or unclassified where LSB has none.
-- Slow: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (radiant_breath.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params       = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem   = xi.ecosystem.LIZARD
    params.attackType  = xi.attackType.MAGICAL
    params.damageType  = xi.damageType.EARTH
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
        [1] = { xi.effect.SLOW, 2500, 0, 60 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

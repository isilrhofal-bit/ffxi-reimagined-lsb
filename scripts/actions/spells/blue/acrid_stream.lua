-----------------------------------
-- Spell: Acrid Stream
-- Deals water damage to enemies within a fan-shaped area originating from the caster. Additional effect: Lowers target's magic defense.
-- Spell cost: 89 MP
-- Monster Type: Voragean
-- Spell Type: Magical (Water)
-- Blue Magic Points: 3
-- Level: 77
-- Casting Time: 3 seconds
-- Recast Time: 23 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage messages 2 and 264 (area), no hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/2oAFD_kGlSbr#packet=5833).
-- No retail evidence: fTP, D multiplier, damage cap and WSC, which are those of rending_deluge.lua
-- (LSB, a level 99 magical spell). The ecosystem is the family of LSB's mob skill lists that use the
-- learn-from mob skill.
-- Magic defense down: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (mobskills/acrid_stream.lua).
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
    params.damageType  = xi.damageType.WATER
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
        [1] = { xi.effect.MAGIC_DEF_DOWN, 20, 0, 120 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

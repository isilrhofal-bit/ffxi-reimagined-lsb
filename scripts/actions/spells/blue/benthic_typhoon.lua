-----------------------------------
-- Spell: Benthic Typhoon
-- Delivers an area attack that lowers enemies' defense and magic defense. Damage varies with TP.
-- Spell cost: 43 MP
-- Monster Type: Voragean
-- Spell Type: Physical (Piercing)
-- Blue Magic Points: 4
-- Level: 83
-- Casting Time: 0.5 seconds
-- Recast Time: 51 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage messages 2 and 264 (area) with hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/3Fo1lGwiVYBt#packet=1302).
-- 1 hit(s) as the help text says; skillchain properties of its blue_spell_list row.
-- No retail evidence: fTP, WSC, attack multiplier and damage cap, which are those of death_scissors.lua (LSB, 1 hit(s)
-- as well); damage type: LSB's mob skill script of the same name. The ecosystem is the family of LSB's
-- mob skill lists that use the learn-from mob skill.
-- Defense and magic defense down: the retail help text names them; power and duration: no retail evidence,
-- LSB convention (mobskills/benthic_typhoon.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.VORAGEAN
    params.tpModifier      = xi.spells.blue.tpMod.DAMAGE
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.PIERCING
    params.skillchainType  = xi.skillchainType.GRAVITATION
    params.skillchainType2 = xi.skillchainType.TRANSFIXION

    params.numHits       = 1
    params.ftp0          = 1.5
    params.ftp1500       = 2.75
    params.ftp3000       = 3.25
    params.ftpAzure      = 3.25
    params.baseDamageCap = 999
    params.attackMult    = 1.7

    params.str_wsc = 0.6

    local damage = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.DEFENSE_DOWN, 30, 0, 60 },
        [2] = { xi.effect.MAGIC_DEF_DOWN, 30, 0, 60 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

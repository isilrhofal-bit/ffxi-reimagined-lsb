-----------------------------------
-- Spell: Barbed Crescent
-- Damage varies with TP. Additional effect: Accuracy Down.
-- Spell cost: 52 MP
-- Monster Type: Undead
-- Spell Type: Physical (Slashing)
-- Blue Magic Points: 2
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 22 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage message 2 with hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/JtXtPMxlBK8D#packet=1598763).
-- 1 hit(s) as the help text says; skillchain properties of its blue_spell_list row.
-- No retail evidence: fTP, WSC, attack multiplier and damage cap, which are those of death_scissors.lua (LSB, 1 hit(s)
-- as well); damage type: LSB's mob skill script of the same name. The ecosystem is the family of LSB's
-- mob skill lists that use the learn-from mob skill.
-- Accuracy down: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (mobskills/barbed_crescent.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.UNDEAD
    params.tpModifier      = xi.spells.blue.tpMod.DAMAGE
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.SLASHING
    params.skillchainType  = xi.skillchainType.DISTORTION
    params.skillchainType2 = xi.skillchainType.SCISSION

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
        [1] = { xi.effect.ACCURACY_DOWN, 100, 0, 180 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

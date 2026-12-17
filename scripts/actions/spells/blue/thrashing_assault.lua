-----------------------------------
-- Spell: Thrashing Assault
-- Delivers a fourfold attack. Damage varies with TP.
-- Spell cost: 119 MP
-- Monster Type: unknown
-- Spell Type: Physical (Slashing)
-- Blue Magic Points: 7
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 60 seconds
-- Skillchain Element(s): Fusion, Transfixion
-----------------------------------
-- Retail: MP, cast and recast time, level, element (none: physical), range and help text from
-- the retail DAT (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); 4 hit(s) as the
-- help text says; hit distortion on its damage results, no knockback (snapshots/results.json).
-- Skillchain: retail closed Fusion and Light with it (snapshots/skillchains.json), so it has Fusion;
-- the second property, Transfixion, is LSB's commented row's, without retail evidence.
-- No retail evidence: damage type, ecosystem, fTP, WSC and damage cap. fTP, WSC and cap are those of
-- quadrastrike.lua (LSB, 4 hit(s) as well); the ecosystem is the family of LSB's mob skill list
-- that uses the learn-from mob skill, or unclassified where LSB has none.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.UNCLASSIFIED
    params.tpModifier      = xi.spells.blue.tpMod.DAMAGE
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.SLASHING
    params.skillchainType  = xi.skillchainType.FUSION
    params.skillchainType2 = xi.skillchainType.TRANSFIXION

    params.numHits       = 4
    params.ftp0          = 1.1875
    params.ftp1500       = 1.1875
    params.ftp3000       = 1.1875
    params.ftpAzure      = 1.1875
    params.baseDamageCap = 100

    params.str_wsc = 0.3

    return xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)
end

return spellObject

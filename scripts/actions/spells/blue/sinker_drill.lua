-----------------------------------
-- Spell: Sinker Drill
-- Delivers a fivefold attack. Damage varies with TP.
-- Spell cost: 91 MP
-- Monster Type: unknown
-- Spell Type: Physical (Piercing)
-- Blue Magic Points: 6
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 20 seconds
-- Skillchain Element(s): Gravitation, Reverberation
-----------------------------------
-- Retail: MP, cast and recast time, level, element (none: physical), range and help text from
-- the retail DAT (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); 5 hit(s) as the
-- help text says; hit distortion on its damage results, no knockback (snapshots/results.json).
-- Skillchain: retail closed Reverberation after Evisceration (Gravitation, Transfixion) and Darkness
-- after Chant du Cygne (Light, Distortion) with it (snapshots/skillchains.json): Gravitation and
-- Reverberation, as LSB's commented blue_spell_list row had them.
-- No retail evidence: damage type, ecosystem, fTP, WSC and damage cap. fTP, WSC and cap are those of
-- amorphic_spikes.lua (LSB, 5 hit(s) as well); the ecosystem is the family of LSB's mob skill list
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
    params.damageType      = xi.damageType.PIERCING
    params.skillchainType  = xi.skillchainType.GRAVITATION
    params.skillchainType2 = xi.skillchainType.REVERBERATION

    params.numHits       = 5
    params.ftp0          = 1.0
    params.ftp1500       = 1.375
    params.ftp3000       = 1.750
    params.ftpAzure      = 2.125
    params.baseDamageCap = 75

    params.dex_wsc = 0.20
    params.int_wsc = 0.20

    return xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)
end

return spellObject

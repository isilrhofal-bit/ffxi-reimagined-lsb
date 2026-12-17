-----------------------------------
-- Spell: Paralyzing Triad
-- Delivers a threefold attack. Additional effect: Paralysis. Damage varies with TP.
-- Spell cost: 33 MP
-- Monster Type: Elemental
-- Spell Type: Physical (Slashing)
-- Blue Magic Points: 6
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 15 seconds
-- Skillchain Element(s): Gravitation
-----------------------------------
-- Retail: MP, cast and recast time, level, element (none: physical), range and help text from
-- the retail DAT (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); 3 hit(s) as the
-- help text says; hit distortion on its damage results, no knockback (snapshots/results.json).
-- Skillchain: no retail evidence; LSB's commented blue_spell_list row.
-- No retail evidence: damage type, ecosystem, fTP, WSC and damage cap. fTP, WSC and cap are those of
-- frenetic_rip.lua (LSB, 3 hit(s) as well); the ecosystem is the family of LSB's mob skill list
-- that uses the learn-from mob skill, or unclassified where LSB has none.
-- Paralysis: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (mind_blast.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.ELEMENTAL
    params.tpModifier      = xi.spells.blue.tpMod.DAMAGE
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.SLASHING
    params.skillchainType  = xi.skillchainType.GRAVITATION

    params.numHits       = 3
    params.ftp0          = 1.359375
    params.ftp1500       = 2.0703125
    params.ftp3000       = 2.359375
    params.ftpAzure      = 2.609375
    params.baseDamageCap = 73
    params.attackMult    = 1.4

    params.str_wsc = 0.2
    params.dex_wsc = 0.2

    local damage = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.PARALYSIS, 20, 0, 90 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

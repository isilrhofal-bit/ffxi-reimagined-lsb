-----------------------------------
-- Spell: Sweeping Gouge
-- Delivers a twofold attack. Additional effect: Decreases defense Additional effect duration varies with TP.
-- Spell cost: 29 MP
-- Monster Type: unknown
-- Spell Type: Physical (Slashing)
-- Blue Magic Points: 6
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 56 seconds
-----------------------------------
-- Retail: MP, cast and recast time, level, element (none: physical), range and help text from
-- the retail DAT (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); 2 hit(s) as the
-- help text says; hit distortion on its damage results, no knockback (snapshots/results.json).
-- Skillchain: no retail evidence and no LSB row: none.
-- No retail evidence: damage type, ecosystem, fTP, WSC and damage cap. fTP, WSC and cap are those of
-- claw_cyclone.lua (LSB, 2 hit(s) as well); the ecosystem is the family of LSB's mob skill list
-- that uses the learn-from mob skill, or unclassified where LSB has none.
-- Defense down: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (seedspray.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.UNCLASSIFIED
    params.tpModifier      = xi.spells.blue.tpMod.DURATION
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.SLASHING
    params.skillchainType  = xi.skillchainType.NONE

    params.numHits       = 2
    params.ftp0          = 1.4375
    params.ftp1500       = 1.4375
    params.ftp3000       = 1.4375
    params.ftpAzure      = 1.4375
    params.baseDamageCap = 23
    params.attackMult    = 1.3

    params.dex_wsc = 0.3

    local damage = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.DEFENSE_DOWN, 8, 0, 120 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

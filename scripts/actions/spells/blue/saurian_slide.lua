-----------------------------------
-- Spell: Saurian Slide
-- Damage varies with TP. Additional effect: Decreases attack.
-- Spell cost: 109 MP
-- Monster Type: Beastmen
-- Spell Type: Physical (Blunt)
-- Blue Magic Points: 7
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 35 seconds
-- Skillchain Element(s): Fragmentation, Distortion
-----------------------------------
-- Retail: MP, cast and recast time, level, element (none: physical), range and help text from
-- the retail DAT (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); 1 hit(s) as the
-- help text says; hit distortion on its damage results, no knockback (snapshots/results.json).
-- Skillchain: no retail evidence; LSB's commented blue_spell_list row.
-- No retail evidence: damage type, ecosystem, fTP, WSC and damage cap. fTP, WSC and cap are those of
-- sudden_lunge.lua (LSB, 1 hit(s) as well); the ecosystem is the family of LSB's mob skill list
-- that uses the learn-from mob skill, or unclassified where LSB has none.
-- Attack down: the retail help text names it; power and duration: no retail evidence, LSB convention
-- (terror_touch.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.BEASTMEN
    params.tpModifier      = xi.spells.blue.tpMod.DAMAGE
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.BLUNT
    params.skillchainType  = xi.skillchainType.FRAGMENTATION
    params.skillchainType2 = xi.skillchainType.DISTORTION

    params.numHits       = 1
    params.ftp0          = 1.5
    params.ftp1500       = 2.5
    params.ftp3000       = 3
    params.ftpAzure      = 3.5
    params.baseDamageCap = 100

    params.agi_wsc = 0.4

    local damage = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.ATTACK_DOWN, 15, 0, 60 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

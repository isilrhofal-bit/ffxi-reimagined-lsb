-----------------------------------
-- Spell: Tourbillion
-- Delivers an area attack. Additional effect duration varies with TP. Additional effect: Weakens defense.
-- Spell cost: 108 MP
-- Monster Type: Arcana
-- Spell Type: Physical (Slashing)
-- Blue Magic Points: 0
-- Level: 97
-- Casting Time: 1 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage messages 2 and 264 (area) with hit distortion and knockback 7 (snapshots/results_left.json,
-- https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30929).
-- 1 hit(s) as the help text says; skillchain properties of its blue_spell_list row.
-- No retail evidence: fTP, WSC, attack multiplier and damage cap, which are those of spiral_spin.lua (LSB, 1 hit(s)
-- as well); damage type: LSB's mob skill script of the same name. The ecosystem is the family of LSB's
-- mob skill lists that use the learn-from mob skill.
-- Defense down: the retail help text names it; retail gave it for 118.4 s (one result, cast by a monster, snapshots/effects_left.json,
-- https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30937). Power: LSB convention (mobskills/tourbillion.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.ARCANA
    params.tpModifier      = xi.spells.blue.tpMod.DURATION
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.SLASHING
    params.skillchainType  = xi.skillchainType.LIGHT
    params.skillchainType2 = xi.skillchainType.FRAGMENTATION

    params.numHits       = 1
    params.ftp0          = 2.0
    params.ftp1500       = 2.0
    params.ftp3000       = 2.0
    params.ftpAzure      = 2.0
    params.baseDamageCap = 999

    params.agi_wsc = 0.3

    local damage = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.DEFENSE_DOWN, 20, 0, 118 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

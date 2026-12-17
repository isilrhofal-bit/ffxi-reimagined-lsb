-----------------------------------
-- Spell: Final Sting
-- Deals damage proportional to HP. Reduces HP to 1 after use. Damage varies with TP.
-- Spell cost: 88 MP
-- Monster Type: Vermin
-- Spell Type: Physical (none)
-- Blue Magic Points: 1
-- Level: 81
-- Casting Time: 5 seconds
-- Recast Time: 11 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage message 2, one result, 0 damage (snapshots/results_left.json, https://lens.sruon.dev/c/lPWsZp1P6-6t#packet=10620).
-- No retail evidence: how the damage follows the caster's HP or TP. LSB convention (mobskills/final_sting.lua):
-- half the caster's HP, as the base damage of one physical hit, so the hit can miss, meet shadows,
-- be parried and has the target's defense applied, as every physical blue magic spell.
-- The caster's HP is then 1, as the help text says. No capture holds the caster's HP, so whether a
-- miss also costs the HP is not settled: here only a landed hit does. Skillchain properties of its
-- blue_spell_list row.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.VERMIN
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.NONE
    params.skillchainType  = xi.skillchainType.FUSION

    params.fixedBaseDamage = math.floor(caster:getHP() * 0.5)
    params.ftp0            = 1
    params.ftp1500         = 1
    params.ftp3000         = 1
    params.ftpAzure        = 1

    local damage = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded > 0 then
        caster:setHP(1)
    end

    return damage
end

return spellObject

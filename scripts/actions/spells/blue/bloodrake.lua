-----------------------------------
-- Spell: Bloodrake
-- Delivers a threefold attack. Damage varies with TP. Additional effect: HP Drain.
-- Spell cost: 99 MP
-- Monster Type: Undead
-- Spell Type: Physical (Slashing)
-- Blue Magic Points: 0
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage message 2 with hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30541).
-- 3 hit(s) as the help text says; skillchain properties of its blue_spell_list row.
-- No retail evidence: fTP, WSC, attack multiplier and damage cap, which are those of frenetic_rip.lua (LSB, 3 hit(s)
-- as well); damage type: LSB's mob skill script of the same name. The ecosystem is the family of LSB's
-- mob skill lists that use the learn-from mob skill.
-- HP drain: the retail help text names it; the caster recovers the damage dealt, as LSB's mob skill
-- (mobskills/bloodrake.lua) drains it, but never more than the target's HP before the hit and never
-- less than 0 (as useDrainSpell bounds a drain).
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
    params.skillchainType  = xi.skillchainType.DARKNESS
    params.skillchainType2 = xi.skillchainType.DISTORTION

    params.numHits       = 3
    params.ftp0          = 1.359375
    params.ftp1500       = 2.0703125
    params.ftp3000       = 2.359375
    params.ftpAzure      = 2.359375
    params.baseDamageCap = 73
    params.attackMult    = 1.4

    params.str_wsc = 0.2
    params.dex_wsc = 0.2

    local targetHP = target:getHP()
    local damage   = xi.spells.blue.usePhysicalSpell(caster, target, spell, params, action)

    if params.hitsLanded <= 0 then
        return damage
    end

    if not target:isUndead() then
        caster:addHP(utils.clamp(damage, 0, targetHP))
    end

    return damage
end

return spellObject

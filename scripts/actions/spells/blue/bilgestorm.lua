-----------------------------------
-- Spell: Bilgestorm
-- Delivers an area attack. Additional effect duration varies with TP. Additional effect: Lowers attack, defense, and accuracy.
-- Spell cost: 122 MP
-- Monster Type: Demon
-- Spell Type: Physical (Blunt)
-- Blue Magic Points: 0
-- Level: 99
-- Casting Time: 1 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage message 2 with hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/-ffNxyOF0hKL#packet=23366).
-- 1 hit(s) as the help text says; skillchain properties of its blue_spell_list row.
-- No retail evidence: fTP, WSC, attack multiplier and damage cap, which are those of spiral_spin.lua (LSB, 1 hit(s)
-- as well); damage type: LSB's mob skill script of the same name. The ecosystem is the family of LSB's
-- mob skill lists that use the learn-from mob skill.
-- Attack, defense and accuracy down: the retail help text names them; power and duration: no retail evidence,
-- LSB convention (mobskills/bilgestorm.lua, the largest of its powers).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem       = xi.ecosystem.DEMON
    params.tpModifier      = xi.spells.blue.tpMod.DURATION
    params.attackType      = xi.attackType.PHYSICAL
    params.damageType      = xi.damageType.BLUNT
    params.skillchainType  = xi.skillchainType.DARKNESS
    params.skillchainType2 = xi.skillchainType.GRAVITATION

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
        [1] = { xi.effect.ATTACK_DOWN, 25, 0, 60 },
        [2] = { xi.effect.DEFENSE_DOWN, 25, 0, 60 },
        [3] = { xi.effect.ACCURACY_DOWN, 25, 0, 60 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

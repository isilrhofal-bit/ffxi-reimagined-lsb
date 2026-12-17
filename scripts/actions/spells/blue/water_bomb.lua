-----------------------------------
-- Spell: Water Bomb
-- Deals water damage to enemies within area of effect. Additional effect: Silence.
-- Spell cost: 67 MP
-- Monster Type: Beastmen
-- Spell Type: Magical (Water)
-- Blue Magic Points: 2
-- Level: 92
-- Casting Time: 2.5 seconds
-- Recast Time: 32.25 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: damage messages 2 and 264 (area), no hit distortion (snapshots/results_left.json, https://lens.sruon.dev/c/1cIYggNPQWAk#packet=16088).
-- No retail evidence: fTP, D multiplier, damage cap and WSC, which are those of rending_deluge.lua
-- (LSB, a level 99 magical spell). The ecosystem is the family of LSB's mob skill lists that use the
-- learn-from mob skill.
-- Silence: the retail help text names it; retail gave it for 93 to 130 s (10th to 90th percentile, 3 results,
-- cast by a monster, snapshots/effects_left.json, https://lens.sruon.dev/c/1cIYggNPQWAk#packet=16089); the duration here is the
-- 90th percentile, as a resist only shortens it. Power: LSB convention (mobskills/water_bomb.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params       = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem   = xi.ecosystem.BEASTMEN
    params.attackType  = xi.attackType.MAGICAL
    params.damageType  = xi.damageType.WATER
    params.dStat       = xi.mod.INT

    local multi = 1.0

    if params.hasAzureLore then
        multi = multi + 1.50
    end

    params.ftp0            = multi
    params.dStatMultiplier = 3.5
    params.baseDamageCap   = 100

    params.str_wsc = 0.2
    params.vit_wsc = 0.2

    local damage = xi.spells.blue.useMagicalSpell(caster, target, spell, params, action)

    if damage <= 0 then
        return damage
    end

    local effectTable =
    {
        [1] = { xi.effect.SILENCE, 1, 0, 130 },
    }

    xi.spells.blue.applyBlueAdditionalEffect(caster, target, params, effectTable)

    return damage
end

return spellObject

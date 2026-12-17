-----------------------------------
-- Spell: Evryone. Grudge
-- Deals dark damage to an enemy.
-- Spell cost: 185 MP
-- Monster Type: Beastmen
-- Spell Type: Magical (Dark)
-- Blue Magic Points: 4
-- Level: 90
-- Casting Time: 6 seconds
-- Recast Time: 18.5 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: no capture of this spell. Retail scales its damage with the tonberries the caster has defeated; LSB
-- keeps no such count, so it deals plain magical damage.
-- No retail evidence: fTP, D multiplier, damage cap and WSC, which are those of rending_deluge.lua
-- (LSB, a level 99 magical spell). The ecosystem is the family of LSB's mob skill lists that use the
-- learn-from mob skill.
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
    params.damageType  = xi.damageType.DARK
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

    return damage
end

return spellObject

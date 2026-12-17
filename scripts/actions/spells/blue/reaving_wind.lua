-----------------------------------
-- Spell: Reaving Wind
-- Reduces TP for enemies within range.
-- Spell cost: 84 MP
-- Monster Type: Bird
-- Spell Type: Magical (Wind)
-- Blue Magic Points: 4
-- Level: 90
-- Casting Time: 4 seconds
-- Recast Time: 26 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: no capture of this spell.
-- TP reduction: the retail help text names it. The amount, the resist roll and its threshold: no
-- retail evidence, LSB convention for a player's TP reduction (feather_tickle.lua): 1500 TP times the
-- resist rate, nothing below a rate of 0.5, no effect on a target without TP.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power           = 1500
    local resistThreshold = 0.5

    local params =
    {
        magicalElement = spell:getElement(),
        actorStat      = xi.mod.INT,
        skillType      = xi.skill.BLUE_MAGIC,
        spellGroup     = spell:getSpellGroup(),
    }

    local resist = xi.combat.magicHitRate.calculateResistRate(caster, target, params)

    if resist < resistThreshold then
        spell:setMsg(xi.msg.basic.MAGIC_RESIST)

        return 0
    end

    if target:getTP() == 0 then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)

        return 0
    end

    target:delTP(power * resist)
    spell:setMsg(xi.msg.basic.MAGIC_TP_REDUCE)

    return 0
end

return spellObject

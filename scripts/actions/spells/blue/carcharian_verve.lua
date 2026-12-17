-----------------------------------
-- Spell: Carcharian Verve
-- Enhances attack and magic attack. Reduces spell interruption rate.
-- Spell cost: 65 MP
-- Monster Type: Aquan
-- Spell Type: Magical (Water)
-- Blue Magic Points: 0
-- Level: 99
-- Casting Time: 1 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: cast only under Unbridled Learning (snapshots/unbridled.json); the result names Attack Boost
-- (message 230 and 266, value 91), which lasted 74.9 to 77.9 s (snapshots/effects.json); the help text
-- names attack, magic attack and spell interruption (Aquaveil). Powers: no retail evidence, LSB
-- convention (triumphant_roar.lua 15, memento_mori.lua 20, aquaveil 1).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 75)

    local landed = false
    landed = target:addStatusEffect(xi.effect.ATTACK_BOOST, { power = 15, duration = duration, origin = caster }) or landed
    landed = target:addStatusEffect(xi.effect.MAGIC_ATK_BOOST, { power = 20, duration = duration, origin = caster }) or landed
    landed = target:addStatusEffect(xi.effect.AQUAVEIL, { power = 1, duration = duration, origin = caster }) or landed

    if not landed then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.ATTACK_BOOST
end

return spellObject

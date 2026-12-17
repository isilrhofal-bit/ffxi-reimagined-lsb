-----------------------------------
-- Spell: Winds of Promy.
-- Removes one detrimental magic effect for party members within range.
-- Spell cost: 36 MP
-- Monster Type: Empty
-- Spell Type: Magical (Light)
-- Blue Magic Points: 5
-- Level: 89
-- Casting Time: 2.5 seconds
-- Recast Time: 17.5 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 341 and 343 (area), one effect removed per target: Bind, Weight, Slow, Addle, Burn to Drown,
-- stat downs, Flash and others (snapshots/results_left.json, https://lens.sruon.dev/c/-ffNxyOF0hKL#packet=21018), or 75 and 283 (no
-- effect). These are the effects Erase removes, so it removes one as erase.lua does.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local effect = target:eraseStatusEffect()

    if effect == xi.effect.NONE then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    else
        spell:setMsg(xi.msg.basic.MAGIC_ERASE)
    end

    return effect
end

return spellObject

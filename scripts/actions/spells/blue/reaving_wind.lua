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
-- TP reduction: the retail help text names it; the amount: no retail evidence, LSB convention
-- (mobskills/reaving_wind.lua, all TP).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    target:setTP(0)
    spell:setMsg(xi.msg.basic.MAGIC_TP_REDUCE)

    return 0
end

return spellObject

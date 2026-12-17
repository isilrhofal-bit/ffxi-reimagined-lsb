-----------------------------------
-- Spell: Ice Carol II
-- Increases ice resistance for party members within the area of effect.
-- Retail gives the Carol effect (Mogsafe, blue_learn_1217: https://lens.sruon.dev/c/0vqlolotF1Ha#packet=709).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell)
    return xi.spells.enhancing.useEnhancingSong(caster, target, spell)
end

return spellObject

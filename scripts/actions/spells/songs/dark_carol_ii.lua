-----------------------------------
-- Spell: Dark Carol II
-- Increases dark resistance for party members within the area of effect.
-- Retail gives the Carol effect (Mogsafe, blue_learn_1217: https://lens.sruon.dev/c/D4kSN6kU_R_H#packet=31693).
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

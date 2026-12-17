-----------------------------------
-- Cruel Joke
-- Family: Dhokmak
-- Description: Inflicts Doom on targets in an area.
-- No retail capture of this TP move's damage or effect values; they follow LSB's convention (TODO: Capture).
-----------------------------------
---@type TMobSkill
local mobskillObject = {}

mobskillObject.onMobSkillCheck = function(target, mob, skill)
    return 0
end

mobskillObject.onMobWeaponSkill = function(mob, target, skill, action)
    skill:setMsg(xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.DOOM, 10, 3, 35)) -- TODO: Capture duration

    return xi.effect.DOOM
end

return mobskillObject

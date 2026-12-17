-----------------------------------
-- Blistering Roar
-- Family: Achuka
-- Description: Inflicts Terror on targets in an area.
-- No retail capture of this TP move's damage or effect values; they follow LSB's convention (TODO: Capture).
-----------------------------------
---@type TMobSkill
local mobskillObject = {}

mobskillObject.onMobSkillCheck = function(target, mob, skill)
    return 0
end

mobskillObject.onMobWeaponSkill = function(mob, target, skill, action)
    skill:setMsg(xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.TERROR, 1, 0, 30)) -- TODO: Capture duration

    return xi.effect.TERROR
end

return mobskillObject

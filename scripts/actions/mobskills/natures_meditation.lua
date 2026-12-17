-----------------------------------
-- Nature's Meditation
-- Family: Chapuli
-- Description: Enhances attack.
-- No retail capture of this TP move's damage or effect values; they follow LSB's convention (TODO: Capture).
-----------------------------------
---@type TMobSkill
local mobskillObject = {}

mobskillObject.onMobSkillCheck = function(target, mob, skill)
    return 0
end

mobskillObject.onMobWeaponSkill = function(mob, target, skill, action)
    skill:setMsg(xi.mobskills.mobBuffMove(mob, xi.effect.ATTACK_BOOST, 15, 0, 60)) -- TODO: Capture power/duration

    return xi.effect.ATTACK_BOOST
end

return mobskillObject

-----------------------------------
-- Foul Waters
-- Family: Acuex
-- Description: Deals water damage to targets in a fan-shaped area. Additional effect: Drown.
-- No retail capture of this TP move's damage or effect values; they follow LSB's convention (TODO: Capture).
-----------------------------------
---@type TMobSkill
local mobskillObject = {}

mobskillObject.onMobSkillCheck = function(target, mob, skill)
    return 0
end

mobskillObject.onMobWeaponSkill = function(mob, target, skill, action)
    local params = {}

    params.baseDamage     = mob:getMainLvl() + 2
    params.fTP            = { 2.10, 2.10, 2.10 } -- TODO: Capture fTPs
    params.element        = xi.element.WATER
    params.attackType     = xi.attackType.MAGICAL
    params.damageType     = xi.damageType.WATER
    params.shadowBehavior = xi.mobskills.shadowBehavior.WIPE_SHADOWS

    local info = xi.mobskills.mobMagicalMove(mob, target, skill, action, params)

    if xi.mobskills.processDamage(mob, target, skill, action, info) then
        target:takeDamage(info.damage, mob, info.attackType, info.damageType)

        xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.DROWN, 15, 0, 60) -- TODO: Capture power/duration
    end

    return info.damage
end

return mobskillObject

-----------------------------------
-- Silent Storm
-- Family: Yanthu, Ungeweder, Escalent
-- Description: Deals wind damage to targets in an area. Additional effect: Silence.
-- Retail (Mogsafe, blue_learn_1217): magical area damage around the monster (https://lens.sruon.dev/c/1vilgdrIZXGx#packet=1408877),
-- and its added effect Silence, 43.8 s median and 49.5 s at the 90th percentile in 11 results (https://lens.sruon.dev/c/1vilgdrIZXGx#packet=1408892).
-- The damage and the effect's power follow LSB's convention; no capture gives them (TODO: Capture).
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
    params.element        = xi.element.WIND
    params.attackType     = xi.attackType.MAGICAL
    params.damageType     = xi.damageType.WIND
    params.shadowBehavior = xi.mobskills.shadowBehavior.WIPE_SHADOWS

    local info = xi.mobskills.mobMagicalMove(mob, target, skill, action, params)

    if xi.mobskills.processDamage(mob, target, skill, action, info) then
        target:takeDamage(info.damage, mob, info.attackType, info.damageType)

        xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.SILENCE, 1, 0, 49)
    end

    return info.damage
end

return mobskillObject

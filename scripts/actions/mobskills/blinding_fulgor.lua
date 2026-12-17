-----------------------------------
-- Blinding Fulgor
-- Family: Yanthu, Escalent
-- Description: Deals light damage to targets in an area. Additional effect: Flash.
-- Retail (Mogsafe, blue_learn_1217): magical area damage around the monster (https://lens.sruon.dev/c/PWhclc1tNFPH#packet=3238),
-- and its added effect Flash, 16.7 s median and 17.1 s at the 90th percentile in 5 results (https://lens.sruon.dev/c/PWhclc1tNFPH#packet=3251).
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
    params.element        = xi.element.LIGHT
    params.attackType     = xi.attackType.MAGICAL
    params.damageType     = xi.damageType.LIGHT
    params.shadowBehavior = xi.mobskills.shadowBehavior.WIPE_SHADOWS

    local info = xi.mobskills.mobMagicalMove(mob, target, skill, action, params)

    if xi.mobskills.processDamage(mob, target, skill, action, info) then
        target:takeDamage(info.damage, mob, info.attackType, info.damageType)

        xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.FLASH, 1, 0, 17)
    end

    return info.damage
end

return mobskillObject

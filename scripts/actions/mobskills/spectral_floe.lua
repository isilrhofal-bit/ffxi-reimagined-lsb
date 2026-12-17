-----------------------------------
-- Spectral Floe
-- Family: Yanthu, Gefyrst (Staumarth), Escalent
-- Description: Deals ice damage to targets in an area. Additional effect: Terror.
-- Retail (Mogsafe, blue_learn_1217): magical area damage around the monster (https://lens.sruon.dev/c/EVvlsvGea1KV#packet=63648),
-- and its added effect Terror, 21.5 s median and 28.7 s at the 90th percentile in 36 results (https://lens.sruon.dev/c/EVvlsvGea1KV#packet=63650).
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
    params.element        = xi.element.ICE
    params.attackType     = xi.attackType.MAGICAL
    params.damageType     = xi.damageType.ICE
    params.shadowBehavior = xi.mobskills.shadowBehavior.WIPE_SHADOWS

    local info = xi.mobskills.mobMagicalMove(mob, target, skill, action, params)

    if xi.mobskills.processDamage(mob, target, skill, action, info) then
        target:takeDamage(info.damage, mob, info.attackType, info.damageType)

        xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.TERROR, 1, 0, 28)
    end

    return info.damage
end

return mobskillObject

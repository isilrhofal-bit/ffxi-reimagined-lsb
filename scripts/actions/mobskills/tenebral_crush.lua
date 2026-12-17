-----------------------------------
-- Tenebral Crush
-- Family: Byrgen (Ancestral Rage), Escalent
-- Description: Deals dark damage to targets in an area. Additional effect: Defense Down.
-- Retail (Mogsafe, blue_learn_1217): magical area damage around the monster (https://lens.sruon.dev/c/UH3CF6rrZgm2#packet=18643),
-- and its added effect Defense Down, 11.2 s in its only result (https://lens.sruon.dev/c/tk741AjIxMP9#packet=567394).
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
    params.element        = xi.element.DARK
    params.attackType     = xi.attackType.MAGICAL
    params.damageType     = xi.damageType.DARK
    params.shadowBehavior = xi.mobskills.shadowBehavior.WIPE_SHADOWS

    local info = xi.mobskills.mobMagicalMove(mob, target, skill, action, params)

    if xi.mobskills.processDamage(mob, target, skill, action, info) then
        target:takeDamage(info.damage, mob, info.attackType, info.damageType)

        xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.DEFENSE_DOWN, 30, 0, 11)
    end

    return info.damage
end

return mobskillObject

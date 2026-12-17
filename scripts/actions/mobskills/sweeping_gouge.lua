-----------------------------------
-- Sweeping Gouge
-- Family: Raaz
-- Description: Delivers a twofold attack to targets in an area. Additional Effect: Defense Down
-- Retail (Mogsafe, blue_spells_1217): animation 2275, up to three targets, hit distortion on
-- its damage. Hit count from the blue magic spell's help text. fTP, damage type and the
-- Defense Down power and duration have no retail evidence (as thrashing_assault.lua).
-----------------------------------
---@type TMobSkill
local mobskillObject = {}

mobskillObject.onMobSkillCheck = function(target, mob, skill)
    return 0
end

mobskillObject.onMobWeaponSkill = function(mob, target, skill, action)
    local params = {}

    params.baseDamage     = mob:getWeaponDmg()
    params.numHits        = 2
    params.fTP            = { 1.0, 1.0, 1.0 } -- TODO: Capture fTPs
    params.attackType     = xi.attackType.PHYSICAL
    params.damageType     = xi.damageType.SLASHING
    params.shadowBehavior = xi.mobskills.shadowBehavior.NUMSHADOWS_2

    local info = xi.mobskills.mobPhysicalMove(mob, target, skill, action, params)

    if xi.mobskills.processDamage(mob, target, skill, action, info) then
        target:takeDamage(info.damage, mob, info.attackType, info.damageType)

        xi.mobskills.mobStatusEffectMove(mob, target, xi.effect.DEFENSE_DOWN, 50, 0, 60) -- TODO: Capture power/duration
    end

    return info.damage
end

return mobskillObject

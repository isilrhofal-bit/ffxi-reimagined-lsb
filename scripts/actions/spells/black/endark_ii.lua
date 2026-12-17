-----------------------------------
-- Spell: Endark II
-- Retail gives Endark (288) for 180 s, named by message 230
-- (Mogsafe, blue_learn_1217: https://lens.sruon.dev/c/YjzTtMYqRinz#packet=5871).
-- Its potency shows in no packet, so it uses Endark's (TODO: Capture).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell)
    local effect = xi.effect.ENDARK
    local magicskill = target:getSkillLevel(xi.skill.DARK_MAGIC)
    local potency = (magicskill / 8) + 12.5

    if target:addStatusEffect(effect, { power = potency, duration = 180, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_GAIN_EFFECT)
    else
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return effect
end

return spellObject

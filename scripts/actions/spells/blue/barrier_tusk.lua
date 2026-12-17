-----------------------------------
-- Spell: Barrier Tusk
-- Reduces the amount of damage you take.
-- Spell cost: 41 MP
-- Monster Type: Beast
-- Spell Type: Magical
-- Blue Magic Points: 3
-- Level: 91
-- Casting Time: 5 seconds
-- Recast Time: 60 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 230, value 116, Phalanx (snapshots/results_left.json, https://lens.sruon.dev/c/0VymEIlSK_4i#packet=34648), for 179.6 to
-- 180.5 s on the caster's own cast (snapshots/buff_durations_left.json, https://lens.sruon.dev/c/9Z_cI6LJJ8Yr#packet=265). LSB's mob skill
-- of the same name gives Defense and Magic Defense Boost; retail names Phalanx.
-- Power: no retail evidence, LSB convention (globals/spells/enhancing_spell.lua, Phalanx at or below 300 skill,
-- with blue magic skill in place of enhancing magic skill).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power    = utils.clamp(math.floor(caster:getSkillLevel(xi.skill.BLUE_MAGIC) / 10) - 2, 0, 35)
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 180)

    if not target:addStatusEffect(xi.effect.PHALANX, { power = power, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.PHALANX
end

return spellObject

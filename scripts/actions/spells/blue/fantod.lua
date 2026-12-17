-----------------------------------
-- Spell: Fantod
-- Enhances attack and magic attack.
-- Spell cost: 12 MP
-- Monster Type: Bird
-- Spell Type: Magical
-- Blue Magic Points: 1
-- Level: 85
-- Casting Time: 0.5 seconds
-- Recast Time: 10 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 230, value 45, Boost (snapshots/results_left.json, https://lens.sruon.dev/c/FsrZ76B8NCfo#packet=7557), for 180.8 to 181.7 s on
-- the caster's own cast (snapshots/buff_durations_left.json, https://lens.sruon.dev/c/gz1B9D3uvgqx#packet=26103).
-- Power: no retail evidence, LSB convention (job_utils/monk.lua, the Boost job ability, 12.5). LSB's Boost raises
-- attack only; the magic attack the help text names has no LSB effect.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power    = 12.5
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 180)

    if not target:addStatusEffect(xi.effect.BOOST, { power = power, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.BOOST
end

return spellObject

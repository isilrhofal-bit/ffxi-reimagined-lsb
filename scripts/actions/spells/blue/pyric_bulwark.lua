-----------------------------------
-- Spell: Pyric Bulwark
-- Resists physical damage.
-- Spell cost: 50 MP
-- Monster Type: Dragon
-- Spell Type: Magical
-- Blue Magic Points: 0
-- Level: 98
-- Casting Time: 1.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 230, value 150, Physical Shield (a monster's cast, snapshots/results_left.json, https://lens.sruon.dev/c/1cIYggNPQWAk#packet=30708).
-- LSB's mob skill of the same name gives Magic Shield; retail names Physical Shield.
-- Power and duration: no retail evidence, LSB convention (mobskills/pyric_bulwark.lua, power 1 and 45 s).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power    = 1
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 45)

    if not target:addStatusEffect(xi.effect.PHYSICAL_SHIELD, { power = power, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.PHYSICAL_SHIELD
end

return spellObject

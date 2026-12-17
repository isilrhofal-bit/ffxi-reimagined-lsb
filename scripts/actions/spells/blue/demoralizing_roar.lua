-----------------------------------
-- Spell: Demoralizing Roar
-- Weakens the attack of enemies within range.
-- Spell cost: 46 MP
-- Monster Type: Lizard
-- Spell Type: Magical
-- Blue Magic Points: 4
-- Level: 80
-- Casting Time: 2.75 seconds
-- Recast Time: 25 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: messages 237, 267 (area) and 284 (resisted), value 147, Attack Down (snapshots/results_left.json,
-- https://lens.sruon.dev/c/9_09Cj8AUOap#packet=62001).
-- Power and duration: no retail evidence, LSB convention (frightful_roar.lua, the blue magic enfeeble that
-- lowers a stat the same way).
-- Resist threshold: no retail evidence, LSB convention (sheep_song.lua, 0.5).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = {}
    params.ecosystem       = xi.ecosystem.LIZARD
    params.effect          = xi.effect.ATTACK_DOWN
    params.power           = 10
    params.tick            = 0
    params.duration        = 180
    params.resistThreshold = 0.5
    params.isGaze          = false
    params.isConal         = false

    return xi.spells.blue.useEnfeeblingSpell(caster, target, spell, params)
end

return spellObject

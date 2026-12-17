-----------------------------------
-- Spell: Absolute Terror
-- Freezes target in fear.
-- Spell cost: 29 MP
-- Monster Type: Dragon
-- Spell Type: Magical
-- Blue Magic Points: 0
-- Level: 96
-- Casting Time: 0.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: message 237, value 28, Terror (a monster's cast) and 655 (complete resist) (snapshots/results_left.json,
-- https://lens.sruon.dev/c/4OW1DtK7JoFt#packet=101770). Cast only under Unbridled Learning.
-- Duration: no retail evidence, LSB convention (blistering_roar.lua, 15 to 45 s).
-- Resist threshold: no retail evidence, LSB convention (sheep_song.lua, 0.5).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = {}
    params.ecosystem       = xi.ecosystem.DRAGON
    params.effect          = xi.effect.TERROR
    params.power           = 1
    params.tick            = 0
    params.duration        = math.randomInt(15, 45)
    params.resistThreshold = 0.5
    params.isGaze          = false
    params.isConal         = false

    return xi.spells.blue.useEnfeeblingSpell(caster, target, spell, params)
end

return spellObject

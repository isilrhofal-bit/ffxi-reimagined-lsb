-----------------------------------
-- Spell: Cruel Joke
-- Inflicts Doom upon enemies within range.
-- Spell cost: 187 MP
-- Monster Type: unknown
-- Spell Type: Magical (Dark)
-- Blue Magic Points: 0
-- Level: 99
-- Casting Time: 3 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json). Cast only under Unbridled Learning.
-- Retail: message 237 and 267 (area), value 15, Doom; 283 (no effect) on 11 of 15 targets
-- (snapshots/results.json); Doom lasted 63 s on a character, cast by a monster
-- (snapshots/effects.json). Power 10 and tick 3: no retail evidence, LSB convention
-- (mobskills/doom.lua). Doom's duration does not shrink with a resist (fixedDuration): a shorter Doom
-- would kill sooner.
-- Resist threshold: no retail evidence, LSB convention (sheep_song.lua, 0.5).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params           = {}
    params.ecosystem       = xi.ecosystem.UNCLASSIFIED
    params.effect          = xi.effect.DOOM
    params.power           = 10
    params.tick            = 3
    params.duration        = 63
    params.resistThreshold = 0.50
    params.isGaze          = false
    params.isConal         = false
    params.fixedDuration   = true

    return xi.spells.blue.useEnfeeblingSpell(caster, target, spell, params)
end

return spellObject

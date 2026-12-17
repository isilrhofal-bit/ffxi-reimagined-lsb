-----------------------------------
-- Spell: Blistering Roar
-- Enemies within range are frozen with fear.
-- Spell cost: 43 MP
-- Monster Type: unknown
-- Spell Type: Magical (Dark)
-- Blue Magic Points: 0
-- Level: 99
-- Casting Time: 0.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json). Cast only under Unbridled Learning.
-- Retail: message 237 and 267 (area), value 28, Terror (snapshots/results.json). Duration: no retail
-- evidence, LSB convention (mobskills/absolute_terror.lua, 15 to 45 s).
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
    params.effect          = xi.effect.TERROR
    params.power           = 1
    params.tick            = 0
    params.duration        = math.randomInt(15, 45)
    params.resistThreshold = 0.50
    params.isGaze          = false
    params.isConal         = false

    return xi.spells.blue.useEnfeeblingSpell(caster, target, spell, params)
end

return spellObject

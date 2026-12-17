-----------------------------------
-- Spell: Mortal Ray
-- Inflicts Doom upon an enemy.
-- Spell cost: 267 MP
-- Monster Type: Demon
-- Spell Type: Magical
-- Blue Magic Points: 4
-- Level: 91
-- Casting Time: 8.5 seconds
-- Recast Time: 22 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: 131 results, all message 75 (no effect) (snapshots/results_left.json, https://lens.sruon.dev/c/01YpYj8jfG7p#packet=2572): no
-- capture shows Doom landing. All 131 were on monsters (35 of them), so on a monster it has no effect.
-- Doom on any other target: the retail help text names it. Power, tick, duration and the gaze check: no retail evidence, LSB
-- convention (mobskills/mortal_ray.lua). A resist does not shorten Doom (fixedDuration, as cruel_joke.lua).
-- Resist threshold: no retail evidence, LSB convention (sheep_song.lua, 0.5).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    if target:isMob() then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)

        return xi.effect.DOOM
    end

    local params           = {}
    params.ecosystem       = xi.ecosystem.DEMON
    params.effect          = xi.effect.DOOM
    params.power           = 10
    params.tick            = 3
    params.duration        = 45
    params.resistThreshold = 0.5
    params.isGaze          = true
    params.isConal         = false
    params.fixedDuration   = true

    return xi.spells.blue.useEnfeeblingSpell(caster, target, spell, params)
end

return spellObject

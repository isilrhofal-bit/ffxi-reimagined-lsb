-----------------------------------
-- Spell: Erratic Flutter
-- Increases attack speed.
-- Spell cost: 92 MP
-- Monster Type: Vermin
-- Spell Type: Magical (Wind)
-- Blue Magic Points: 4
-- Level: 99
-- Casting Time: 2 seconds
-- Recast Time: 45 seconds
-----------------------------------
-- MP, cast and recast time, level, element and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: the result gives Haste (message 230 and, with Diffusion, 266, value 33), for 297 to 300 s on
-- the caster's own cast (snapshots/effects.json). Power: no retail evidence, LSB convention
-- (animating_wail.lua, 1500).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 300)

    if not target:addStatusEffect(xi.effect.HASTE, { power = 1500, duration = duration, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.HASTE
end

return spellObject

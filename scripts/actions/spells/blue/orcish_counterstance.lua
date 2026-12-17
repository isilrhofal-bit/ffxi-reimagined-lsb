-----------------------------------
-- Spell: O. Counterstance
-- Increases the caster's chance of countering.
-- Spell cost: 18 MP
-- Monster Type: Beastmen
-- Spell Type: Magical
-- Blue Magic Points: 5
-- Level: 98
-- Casting Time: 4 seconds
-- Recast Time: 11 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json).
-- Retail: no capture of this spell.
-- Power and duration: no retail evidence, LSB convention (mobskills/orcish_counterstance.lua).
-- The core halves the defense of anyone with Counterstance of sub id 0 (the monk ability,
-- battle_entity.cpp). No retail capture shows this spell, so nothing shows it lowering defense:
-- it gives Counterstance with sub id 696, which keeps the counter rate (effects/counterstance.lua)
-- without the defense loss.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local power    = 10
    local duration = xi.spells.blue.calculateDurationWithDiffusion(caster, 60)

    if not target:addStatusEffect(xi.effect.COUNTERSTANCE, { power = power, duration = duration, subType = xi.magic.spell.ORCISH_COUNTERSTANCE, origin = caster }) then
        spell:setMsg(xi.msg.basic.MAGIC_NO_EFFECT)
    end

    return xi.effect.COUNTERSTANCE
end

return spellObject

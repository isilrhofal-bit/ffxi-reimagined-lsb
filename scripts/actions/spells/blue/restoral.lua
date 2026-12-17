-----------------------------------
-- Spell: Restoral
-- Restores the caster's HP.
-- Spell cost: 127 MP
-- Monster Type: Archaic Machine
-- Spell Type: Magical (Light)
-- Blue Magic Points: 7
-- Level: 99
-- Casting Time: 2 seconds
-- Recast Time: 10 seconds
-----------------------------------
-- MP, cast and recast time, level, element, target (the caster only) and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json). Retail: message 7 (recovers HP), 109 to
-- 1352 HP
-- (snapshots/results.json). Cure formula: no retail evidence, LSB convention (magic_fruit.lua).
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params = {}

    params.minCure         = 250
    params.divisor0        = 0.6666
    params.constant0       = 130
    params.powerThreshold1 = 319
    params.divisor1        = 1
    params.constant1       = 210
    params.powerThreshold2 = 559
    params.divisor2        = 2.8333
    params.constant2       = 391

    return xi.spells.blue.useCuringSpell(caster, target, spell, params)
end

return spellObject

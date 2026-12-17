-----------------------------------
-- Spell: Atramentous Libations
-- Steals HP from enemies within range. Ineffective against undead.
-- Spell cost: 164 MP
-- Monster Type: Undead
-- Spell Type: Magical (Dark)
-- Blue Magic Points: 6
-- Level: 99
-- Casting Time: 4 seconds
-- Recast Time: 52 seconds
-----------------------------------
-- MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json). Retail: message 227 (drains HP), 657 to
-- 723
-- (snapshots/results.json), from two casts by a monster (Disdained One); no player cast was captured.
-- Damage: useDrainSpell's base is floor(blue magic skill * 0.11) * dmgMultiplier. With LSB's level 99
-- skill cap, 424, the base is 46; dmgMultiplier 15 gives 690, inside 657 to 723. Fitted under that
-- assumption: the monster's skill, gear and magic attack are not in the captures.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params      = {}
    params.ecosystem  = xi.ecosystem.UNDEAD
    params.attackType = xi.attackType.MAGICAL
    params.damageType = xi.damageType.DARK

    params.dmgMultiplier = 15

    return xi.spells.blue.useDrainSpell(caster, target, spell, params, 0, false, action)
end

return spellObject

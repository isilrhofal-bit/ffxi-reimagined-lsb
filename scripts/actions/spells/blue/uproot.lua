-----------------------------------
-- Spell: Uproot
-- Deals light damage to enemies within range. Also removes status ailments from caster.
-- Spell cost: 88 MP
-- Monster Type: unknown
-- Spell Type: Magical (Light)
-- Blue Magic Points: 0
-- Level: 99
-- Casting Time: 1.5 seconds
-- Recast Time: 30 seconds
-----------------------------------
-- Retail: MP, cast and recast time, level, element, range, area and help text from the retail DAT
-- (tools/mogsafe/changes/blue_spells_1217/dat_spells.json); damage messages 2 and 264 (area), no hit
-- distortion, no knockback (snapshots/results.json).
-- No retail evidence: ecosystem, fTP, D multiplier, damage cap and WSC, which are those of
-- rending_deluge.lua (LSB, the level 99 magical spell that has a script); the ecosystem is the family
-- of LSB's mob skill list that uses the learn-from mob skill, or unclassified where LSB has none.
-- The retail help text: it also removes status ailments from the caster. Retail captures cannot settle
-- which: the only Uproot casts in them are a monster's, whose status list no capture shows. Done once
-- per cast, on the primary target's turn: every erasable effect (eraseAllStatusEffect) and every
-- ailment a -na spell removes (poisona.lua to cursna.lua), which Erase leaves; not Doom.
-----------------------------------
---@type TSpell
local spellObject = {}

spellObject.onMagicCastingCheck = function(caster, target, spell)
    return 0
end

spellObject.onSpellCast = function(caster, target, spell, action)
    local params       = xi.spells.blue.getDefaultParams(caster)
    params.ecosystem   = xi.ecosystem.UNCLASSIFIED
    params.attackType  = xi.attackType.MAGICAL
    params.damageType  = xi.damageType.LIGHT
    params.dStat       = xi.mod.INT

    local multi = 1.0

    if params.hasAzureLore then
        multi = multi + 1.50
    end

    params.ftp0            = multi
    params.dStatMultiplier = 3.5
    params.baseDamageCap   = 100

    params.str_wsc = 0.2
    params.vit_wsc = 0.2

    -- The ailments of Poisona, Paralyna, Blindna, Silena, Stona, Viruna and Cursna (not Doom).
    local naAilments =
    {
        xi.effect.POISON,
        xi.effect.PARALYSIS,
        xi.effect.BLINDNESS,
        xi.effect.SILENCE,
        xi.effect.PETRIFICATION,
        xi.effect.DISEASE,
        xi.effect.PLAGUE,
        xi.effect.CURSE_I,
        xi.effect.CURSE_II,
        xi.effect.BANE,
    }

    if target:getID() == spell:getPrimaryTargetID() then
        caster:eraseAllStatusEffect()

        for _, ailment in ipairs(naAilments) do
            caster:delStatusEffect(ailment)
        end
    end

    return xi.spells.blue.useMagicalSpell(caster, target, spell, params, action)
end

return spellObject

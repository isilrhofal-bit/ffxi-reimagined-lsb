-----------------------------------
-- xi.effect.REIVE_MARK
-----------------------------------
---@type TEffect
local effectObject = {}

effectObject.onEffectGain = function(target, effect)
    if target:getPet() then
        target:getPet():copyStatusEffect(effect)
    end

    xi.reives.onMarkGain(target, effect)
end

effectObject.onEffectTick = function(target, effect)
end

effectObject.onEffectLose = function(target, effect)
    if target:getPet() then
        target:getPet():delStatusEffect(xi.effect.REIVE_MARK)
    end

    xi.reives.onMarkLose(target, effect)
end

return effectObject

-----------------------------------
-- Area: Cirdas_Caverns
-----------------------------------
zones = zones or {}

zones[xi.zone.CIRDAS_CAVERNS] =
{
    text =
    {
        ITEM_CANNOT_BE_OBTAINED       = 6387, -- You cannot obtain the <item>. Come back after sorting your inventory.
        ITEM_OBTAINED                 = 6395, -- Obtained: <item>.
        GIL_OBTAINED                  = 6396, -- Obtained <number> gil.
        KEYITEM_OBTAINED              = 6398, -- Obtained key item: <keyitem>.
        CARRIED_OVER_POINTS           = 7006, -- You have carried over <number> login point[/s].
        LOGIN_CAMPAIGN_UNDERWAY       = 7007, -- The [/January/February/March/April/May/June/July/August/September/October/November/December] <number> Login Campaign is currently underway!
        LOGIN_NUMBER                  = 7008, -- In celebration of your most recent login (login no. <number>), we have provided you with <number> points! You currently have a total of <number> points.
        MEMBERS_LEVELS_ARE_RESTRICTED = 7028, -- Your party is unable to participate because certain members' levels are restricted.
        ALTER_EGOS_NO_ENMITY          = 7037, -- Alter egos may be used here without any effect on enmity.
        FISHING_MESSAGE_OFFSET        = 7073, -- You can't fish here.
        REIVE_JOINED                  = 7175, -- <player> has joined the [Lair/Colonization/Wildskeeper] Reive!
        WILDSKEEPER_ELIGIBLE          = 7176, -- You are now eligible to participate in the Wildskeeper Reive.
        WILDSKEEPER_NOT_ELIGIBLE      = 7177, -- You are no longer eligible to participate in the Wildskeeper Reive.
        REIVE_STRAYED                 = 7178, -- You have strayed too far from the [Lair/Colonization/Wildskeeper] Reive! You will be discharged in <number> second[/s].
        REIVE_DISCHARGE_COUNTDOWN     = 7179, -- You will be discharged in <number> second[/s].
        REIVE_REMOVED                 = 7180, -- You have been removed from the [Lair/Colonization/Wildskeeper] Reive.
        REIVE_RETURNED                = 7181, -- You have returned to the [Lair/Colonization/Wildskeeper] Reive.
        REIVE_VICTORIOUS              = 7182, -- <player> is victorious in the [Lair/Colonization/Wildskeeper] Reive!
        REIVE_LOCKOUT                 = 7183, -- You are unable to participate in a reive for the next <number> minute[/s].
        REIVE_NO_EXP                  = 7184, -- <player> did not receive any experience points.
        REIVE_EXP_STORED              = 7185, -- <player>'s experience points have been stored because [he/she] has been defeated.
        REIVE_BAYLD_OBTAINED          = 7186, -- <player> obtained <number> bayld!
        REIVE_NO_BAYLD                = 7187, -- <player> did not obtain any bayld.
        REIVE_BAYLD_STORED            = 7188, -- <player>'s bayld has been stored because [he/she] has been defeated.
        RIVER_UNSUITABLE_FOR_SWIMMING = 7780, -- This river is not suitable for swimming.
        SHARP_THORNS_PROTRUDE         = 7882, -- Sharp thorns protrude from the surface.
    },
    mob =
    {
        REIVE_MOB_OFFSET = GetFirstID('Knotted_Root'),
    },
    npc =
    {
        CASTOFF_POINT_OFFSET   = GetFirstID('Castoff_Point'),
        REIVE_COLLISION_OFFSET = GetFirstID('_pim'),
        SCALABLE_AREA_OFFSET   = GetFirstID('Scalable_Area'),
    },
}

return zones[xi.zone.CIRDAS_CAVERNS]

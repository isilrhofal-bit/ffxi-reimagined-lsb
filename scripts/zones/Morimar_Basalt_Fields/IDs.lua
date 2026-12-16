-----------------------------------
-- Area: Morimar_Basalt_Fields
-----------------------------------
zones = zones or {}

zones[xi.zone.MORIMAR_BASALT_FIELDS] =
{
    text =
    {
        ITEM_CANNOT_BE_OBTAINED       = 6387, -- You cannot obtain the <item>. Come back after sorting your inventory.
        ITEM_OBTAINED                 = 6395, -- Obtained: <item>.
        GIL_OBTAINED                  = 6396, -- Obtained <number> gil.
        KEYITEM_OBTAINED              = 6398, -- Obtained key item: <keyitem>.
        NOTHING_OUT_OF_ORDINARY       = 6409, -- There is nothing out of the ordinary here.
        CARRIED_OVER_POINTS           = 7006, -- You have carried over <number> login point[/s].
        LOGIN_CAMPAIGN_UNDERWAY       = 7007, -- The [/January/February/March/April/May/June/July/August/September/October/November/December] <number> Login Campaign is currently underway!
        LOGIN_NUMBER                  = 7008, -- In celebration of your most recent login (login no. <number>), we have provided you with <number> points! You currently have a total of <number> points.
        BAYLD_OBTAINED                = 7012, -- You have obtained <number> bayld!
        YOU_HAVE_LEARNED              = 7020, -- You have learned <keyitem>!
        MEMBERS_LEVELS_ARE_RESTRICTED = 7028, -- Your party is unable to participate because certain members' levels are restricted.
        ALTER_EGOS_NO_ENMITY          = 7037, -- Alter egos may be used here without any effect on enmity.
        FISHING_MESSAGE_OFFSET        = 7073, -- You can't fish here.
        FOUND_ITEM_WITH_EASE          = 7163, -- It appears your chocobo found this item with ease.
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
        WAYPOINT_ATTUNED              = 7612, -- Your <keyitem> has been attuned to a geomagnetic fount[/ at the frontier station/ at Frontier Bivouac #1/ at Frontier Bivouac #2/ at Frontier Bivouac #3/ at Frontier Bivouac #4/ at Frontier Bivouac #5]!
        EXPENDED_KINETIC_UNITS        = 7621, -- You have expended <number> kinetic unit[/s] and will be transported to another locale.
        INSUFFICIENT_UNITS            = 7622, -- Your stock of kinetic units is insufficient.
        REACHED_KINETIC_UNIT_LIMIT    = 7623, -- You have reached your limit of kinetic units and cannot charge your artifact any further.
        CANNOT_RECEIVE_KINETIC        = 7624, -- There is no response. You apparently cannot receive kinetic units from this item.
        ARTIFACT_HAS_BEEN_CHARGED     = 7625, -- Your artifact has been charged with <number> kinetic unit[/s]. Your current stock of kinetic units totals <number>.
        ARTIFACT_TERMINAL_VOLUME      = 7626, -- Your artifact has been charged to its terminal volume of kinetic units.
        SURPLUS_LOST_TO_AETHER        = 7627, -- A surplus of <number> kinetic unit[/s] has been lost to the aether.
        LEARNS_SPELL                  = 7875, -- <name> learns <spell>!
        UNCANNY_SENSATION             = 7877, -- You are assaulted by an uncanny sensation.
        RIVER_UNSUITABLE_FOR_SWIMMING = 7886, -- This river is not suitable for swimming.
        SHARP_THORNS_PROTRUDE         = 8038, -- Sharp thorns protrude from the surface.
        HOMEPOINT_SET                 = 8191, -- Home point set!
    },
    mob =
    {
        REIVE_MOB_OFFSET = GetFirstID('Bedrock_Crag'),
    },
    npc =
    {
        CASTOFF_POINT_OFFSET   = GetFirstID('Castoff_Point'),
        REIVE_COLLISION_OFFSET = GetFirstID('_7d0'),
        SCALABLE_AREA_OFFSET   = GetFirstID('Scalable_Area'),
    },
}

return zones[xi.zone.MORIMAR_BASALT_FIELDS]

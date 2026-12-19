-----------------------------------
-- Town life: the plan of each town area. Read by modules/local/lua/town_life/engine.lua.
-- Another town follows with data only: its block here, its crowd spots file, and its folders in
-- tools/town_life/build_town_life_data.py (gates and looks).
--
-- Hours are Vana'diel hours (0 to 24, minutes as fractions); a window is from <= hour < to.
-- One Vana'diel hour is 2 minutes 24 seconds of real time.
--
--   crowd     adventurers by hour: { from, to, count } (the ported crowds)
--   levels    their level brackets and weights (looks.lua outfits)
--   folk      races of the townspeople and their weights (looks.lua citizens)
--   speed     base speeds: walk (townspeople), hurry (catching up), play (children at play)
--   families  each one family that goes out from the Mog House in its window and home at its end
--   play      play areas: children run around within radius yalms of the centre by day
--   places    work places, named; a role's work names one of these
--
-- Coordinates were checked against the zones' navmeshes (tools/town_life/check_town_life_nav.py).
-----------------------------------
local towns = {}

local sandoriaLevels =
{
    [10] = 8, [20] = 6, [30] = 5, [40] = 4, [50] = 4, [60] = 4, [70] = 4, [80] = 4, [90] = 5, [99] = 56,
}

-- Elvaan most, then Hume, a few Mithra (the races of the child looks: engine.lua childRace)
local sandoriaFolk =
{
    [xi.race.ELVAAN_M] = 34,
    [xi.race.ELVAAN_F] = 34,
    [xi.race.HUME_M]   = 13,
    [xi.race.HUME_F]   = 13,
    [xi.race.MITHRA]   = 6,
}

local sandoriaSpeed =
{
    walk = 25, hurry = 40, play = 45,
}

towns[230] = -- Southern San d'Oria
{
    name     = 'Southern San d\'Oria',
    spots    = 'sandoria',
    levels   = sandoriaLevels,
    folk     = sandoriaFolk,
    speed    = sandoriaSpeed,
    crowd    =
    {
        { from = 0,  to = 6,  count = 10 },
        { from = 6,  to = 20, count = 16 },
        { from = 20, to = 24, count = 12 },
    },
    families =
    {
        { from = 7, to = 18 },
        { from = 9, to = 19 },
    },
    play     =
    {
        { name = 'the square by the auction house', x = 11.000, y = 1.890, z = -82.000, radius = 6, count = 4, from = 8, to = 17 },
        { name = 'the west well', x = -124.000, y = -6.200, z = 90.000, radius = 5, count = 3, from = 9, to = 16 },
    },
    places   =
    {
        tavern = { x = -140.000, y = -3.240, z = 30.000, rot = 100 },
    },
}

towns[231] = -- Northern San d'Oria
{
    name     = 'Northern San d\'Oria',
    spots    = 'sandoria',
    levels   = sandoriaLevels,
    folk     = sandoriaFolk,
    speed    = sandoriaSpeed,
    crowd    =
    {
        { from = 0,  to = 6,  count = 9 },
        { from = 6,  to = 20, count = 14 },
        { from = 20, to = 24, count = 11 },
    },
    families =
    {
        { from = 7, to = 17 },
        { from = 10, to = 19 },
    },
    play     =
    {
        { name = 'the square by Taurette', x = -158.000, y = -0.210, z = 92.000, radius = 6, count = 3, from = 8, to = 17 },
        { name = 'the cathedral steps', x = -124.000, y = -0.200, z = 176.000, radius = 5, count = 3, from = 10, to = 17 },
    },
    places   =
    {
        smithy  = { x = -190.000, y = 3.800, z = 160.000, rot = 5 },
        stables = { x = 26.000, y = -0.200, z = 82.000, rot = 128 },
        guild   = { x = -158.000, y = -0.200, z = 135.000, rot = 207 },
    },
}

towns[232] = -- Port San d'Oria
{
    name     = 'Port San d\'Oria',
    spots    = 'sandoria',
    levels   = sandoriaLevels,
    folk     = sandoriaFolk,
    speed    = sandoriaSpeed,
    crowd    =
    {
        { from = 0,  to = 6,  count = 9 },
        { from = 6,  to = 20, count = 14 },
        { from = 20, to = 24, count = 10 },
    },
    families =
    {
        { from = 8, to = 18 },
    },
    play     =
    {
        { name = 'the square by Miene', x = -6.000, y = -4.200, z = -76.000, radius = 7, count = 4, from = 8, to = 17 },
    },
    places   =
    {
        dock      = { x = 30.000, y = -1.200, z = -48.000, rot = 161 },
        warehouse = { x = 74.000, y = -16.290, z = -126.000, rot = 162 },
        shop      = { x = -20.000, y = -4.200, z = -104.000, rot = 216 },
        stall     = { x = -67.000, y = -4.220, z = -109.000, rot = 163 },
    },
}

-- Roles: one person each, the same person in every area (name and look come from the key). They live
-- in `home` (the Mog House) and work at `work` (area, place) from `from` to `to`. With home and work in
-- two areas they go out through the zone line between them: they leave home in the hour before `from`,
-- arrive at work half an hour later, leave work at `to` and are home within the hour after. The two
-- areas must have a zone line between them (gates.lua).
towns.roles =
{
    { key = 'dockhand',    race = xi.race.ELVAAN_M, home = 231, work = 232, place = 'dock',      from = 7,  to = 17 },
    { key = 'clerk',       race = xi.race.ELVAAN_F, home = 231, work = 232, place = 'warehouse', from = 8,  to = 18 },
    { key = 'apprentice',  race = xi.race.HUME_M,   home = 232, work = 231, place = 'smithy',    from = 7,  to = 18 },
    { key = 'tavern_hand', race = xi.race.HUME_F,   home = 231, work = 230, place = 'tavern',    from = 10, to = 21 },
    { key = 'groom',       race = xi.race.ELVAAN_M, home = 230, work = 231, place = 'stables',   from = 8,  to = 17 },
    { key = 'shopkeeper',  race = xi.race.ELVAAN_F, home = 232, work = 232, place = 'shop',      from = 8,  to = 18 },
    { key = 'stallholder', race = xi.race.MITHRA,   home = 232, work = 232, place = 'stall',     from = 9,  to = 16 },
}

return towns

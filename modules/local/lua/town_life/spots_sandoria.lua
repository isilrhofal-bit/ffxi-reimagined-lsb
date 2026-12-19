-----------------------------------
-- Town life: crowd spots of the three San d'Oria areas.
-- Ported from XI: Forever Offline by Hurami89 (https://github.com/Hurami89/xi-forever-offline-server,
-- commit bbda0afa46, modules/custom/lua/crowds_data.lua, made by crowds/build_crowds_data.py of
-- https://github.com/Hurami89/xi-forever-offline from LandSandBoat's npcs.yaml and navmeshes).
-- GPL-3.0, the same as this project.
--
-- kind: rest (beside a Home Point), ah (at an Auction Counter), idle (beside a townsperson).
-- The comment names the NPC or counter the spot stands beside. The spots were placed on walkable
-- floor by the original builder; tools/town_life/check_town_life_nav.py checks them against our
-- navmeshes, and the module snaps every spot onto the navmesh again at run time.
-----------------------------------
local spots = {}

spots[230] =
{
    { kind = 'idle', x = -64.820, y = 2.000, z = -6.685, rot = 52 }, -- Corua
    { kind = 'idle', x = -68.803, y = 1.963, z = -10.246, rot = 242 }, -- Corua
    { kind = 'idle', x = -67.133, y = 2.000, z = -4.883, rot = 37 }, -- Corua
    { kind = 'idle', x = 66.406, y = 2.000, z = -11.796, rot = 168 }, -- Phamelise
    { kind = 'idle', x = 67.420, y = 2.000, z = -5.058, rot = 98 }, -- Phamelise
    { kind = 'idle', x = 68.006, y = 2.000, z = -9.625, rot = 142 }, -- Phamelise
    { kind = 'idle', x = 74.676, y = 2.000, z = -2.060, rot = 159 }, -- Apairemant
    { kind = 'idle', x = 76.456, y = 2.000, z = 1.666, rot = 110 }, -- Apairemant
    { kind = 'idle', x = 72.265, y = 2.000, z = -4.793, rot = 196 }, -- Apairemant
    { kind = 'idle', x = -143.185, y = -3.173, z = 34.977, rot = 5 }, -- Raimbroy
    { kind = 'idle', x = -142.037, y = -3.119, z = 32.144, rot = 209 }, -- Raimbroy
    { kind = 'idle', x = -140.269, y = -3.057, z = 32.147, rot = 182 }, -- Raimbroy
    { kind = 'idle', x = -143.450, y = -6.047, z = 46.561, rot = 216 }, -- Benaige
    { kind = 'idle', x = -139.764, y = -6.062, z = 45.221, rot = 178 }, -- Benaige
    { kind = 'idle', x = -140.164, y = -6.030, z = 47.115, rot = 174 }, -- Benaige
    { kind = 'idle', x = -135.716, y = -6.075, z = 46.353, rot = 157 }, -- Aveline
    { kind = 'idle', x = -140.978, y = -6.003, z = 48.539, rot = 246 }, -- Aveline
    { kind = 'idle', x = -137.948, y = -6.057, z = 46.416, rot = 177 }, -- Aveline
    { kind = 'idle', x = 89.894, y = 0.207, z = 115.440, rot = 237 }, -- Shilah
    { kind = 'idle', x = 91.033, y = 0.790, z = 119.755, rot = 35 }, -- Shilah
    { kind = 'idle', x = 91.679, y = -0.124, z = 115.618, rot = 225 }, -- Shilah
    { kind = 'idle', x = 10.326, y = 2.099, z = -93.590, rot = 49 }, -- Ferdoulemiont
    { kind = 'idle', x = 12.060, y = 2.103, z = -91.874, rot = 73 }, -- Ferdoulemiont
    { kind = 'idle', x = 14.898, y = 2.200, z = -98.030, rot = 150 }, -- Ferdoulemiont
    { kind = 'idle', x = -142.474, y = -2.000, z = 18.644, rot = 50 }, -- Lusiane
    { kind = 'idle', x = -137.841, y = -2.186, z = 12.154, rot = 155 }, -- Lusiane
    { kind = 'idle', x = -140.113, y = -2.086, z = 17.432, rot = 77 }, -- Lusiane
    { kind = 'idle', x = -140.206, y = -6.000, z = -8.128, rot = 93 }, -- Ostalie
    { kind = 'idle', x = -147.538, y = -6.000, z = -10.468, rot = 13 }, -- Ostalie
    { kind = 'idle', x = -142.006, y = -6.000, z = -9.132, rot = 83 }, -- Ostalie
    { kind = 'idle', x = 65.567, y = 0.000, z = 60.394, rot = 238 }, -- Ashene
    { kind = 'idle', x = 71.553, y = -0.041, z = 60.964, rot = 140 }, -- Ashene
    { kind = 'idle', x = 69.823, y = 0.000, z = 65.985, rot = 75 }, -- Ashene
    { kind = 'idle', x = -182.662, y = -1.091, z = 10.823, rot = 10 }, -- Faulpie
    { kind = 'idle', x = -179.228, y = -1.015, z = 12.522, rot = 59 }, -- Faulpie
    { kind = 'idle', x = -179.857, y = -1.050, z = 6.459, rot = 203 }, -- Faulpie
    { kind = 'idle', x = -193.786, y = -8.800, z = 11.050, rot = 174 }, -- Kueh Igunahmori
    { kind = 'idle', x = -196.178, y = -8.800, z = 10.013, rot = 209 }, -- Kueh Igunahmori
    { kind = 'idle', x = -192.261, y = -8.800, z = 14.863, rot = 104 }, -- Kueh Igunahmori
    { kind = 'idle', x = -183.246, y = -8.800, z = 28.766, rot = 13 }, -- Hanaa Punaa
    { kind = 'idle', x = -182.168, y = -8.800, z = 25.976, rot = 232 }, -- Hanaa Punaa
    { kind = 'idle', x = -181.716, y = -8.800, z = 27.792, rot = 4 }, -- Hanaa Punaa
    { kind = 'idle', x = 73.839, y = -0.072, z = 40.938, rot = 129 }, -- Rosel
    { kind = 'idle', x = 70.096, y = -0.091, z = 38.379, rot = 189 }, -- Rosel
    { kind = 'idle', x = 71.918, y = -0.151, z = 37.439, rot = 171 }, -- Rosel
    { kind = 'idle', x = 69.172, y = -0.060, z = 36.604, rot = 181 }, -- Carautia
    { kind = 'idle', x = 68.628, y = -0.042, z = 35.095, rot = 190 }, -- Carautia
    { kind = 'idle', x = 68.694, y = -0.029, z = 42.425, rot = 68 }, -- Carautia
    { kind = 'idle', x = 95.593, y = 1.000, z = -57.580, rot = 132 }, -- Ambrotien
    { kind = 'idle', x = 88.582, y = 0.900, z = -57.902, rot = 251 }, -- Ambrotien
    { kind = 'idle', x = 96.582, y = 0.994, z = -55.638, rot = 108 }, -- Ambrotien
    { kind = 'idle', x = -11.605, y = 1.837, z = -25.428, rot = 66 }, -- Arpetion
    { kind = 'idle', x = -13.306, y = 1.813, z = -28.921, rot = 31 }, -- Arpetion
    { kind = 'idle', x = -14.880, y = 1.838, z = -26.451, rot = 37 }, -- Arpetion
    { kind = 'ah', x = 9.708, y = 1.810, z = -28.158, rot = 75 }, -- Auction Counter
    { kind = 'ah', x = 10.761, y = 1.803, z = -29.439, rot = 99 }, -- Auction Counter
    { kind = 'ah', x = -8.905, y = 1.800, z = -29.043, rot = 63 }, -- Auction Counter
    { kind = 'ah', x = -10.514, y = 1.800, z = -29.680, rot = 26 }, -- Auction Counter
    { kind = 'ah', x = 2.640, y = -3.200, z = -37.925, rot = 73 }, -- Auction Counter
    { kind = 'ah', x = 0.735, y = -3.200, z = -38.134, rot = 35 }, -- Auction Counter
    { kind = 'ah', x = -3.090, y = -3.200, z = -38.121, rot = 88 }, -- Auction Counter
    { kind = 'ah', x = -5.108, y = -3.200, z = -37.345, rot = 43 }, -- Auction Counter
    { kind = 'ah', x = -1.245, y = -3.200, z = -38.174, rot = 110 }, -- Auction Counter
    { kind = 'idle', x = -9.340, y = 2.135, z = -3.024, rot = 178 }, -- Ailevia
    { kind = 'idle', x = -7.549, y = 2.095, z = -4.519, rot = 168 }, -- Ailevia
    { kind = 'idle', x = -7.349, y = 2.019, z = 1.611, rot = 104 }, -- Ailevia
    { kind = 'rest', x = -83.785, y = 1.000, z = -68.814, rot = 167 }, -- Home Point #1
    { kind = 'rest', x = -83.666, y = 1.000, z = -66.587, rot = 131 }, -- Home Point #1
    { kind = 'rest', x = -85.112, y = 1.000, z = -63.705, rot = 69 }, -- Home Point #1
    { kind = 'rest', x = -82.825, y = 1.000, z = -62.836, rot = 90 }, -- Home Point #1
    { kind = 'rest', x = -88.589, y = 1.000, z = -64.035, rot = 27 }, -- Home Point #1
    { kind = 'rest', x = -89.747, y = 1.000, z = -67.629, rot = 245 }, -- Home Point #1
    { kind = 'rest', x = 42.863, y = 1.855, z = -33.379, rot = 26 }, -- Home Point #2
    { kind = 'rest', x = 45.984, y = 1.823, z = -31.526, rot = 75 }, -- Home Point #2
    { kind = 'rest', x = 41.292, y = 1.920, z = -36.164, rot = 244 }, -- Home Point #2
    { kind = 'rest', x = 46.803, y = 1.800, z = -34.480, rot = 117 }, -- Home Point #2
    { kind = 'rest', x = 42.935, y = 1.829, z = -35.085, rot = 254 }, -- Home Point #2
    { kind = 'rest', x = 42.970, y = 1.875, z = -36.763, rot = 227 }, -- Home Point #2
    { kind = 'rest', x = 137.893, y = -2.000, z = 124.156, rot = 20 }, -- Home Point #3
    { kind = 'rest', x = 138.344, y = -2.115, z = 120.701, rot = 217 }, -- Home Point #3
    { kind = 'rest', x = 137.240, y = -2.133, z = 122.447, rot = 248 }, -- Home Point #3
    { kind = 'rest', x = 143.202, y = -2.000, z = 120.486, rot = 155 }, -- Home Point #3
    { kind = 'rest', x = 139.980, y = -2.000, z = 125.877, rot = 64 }, -- Home Point #3
    { kind = 'rest', x = 135.776, y = -2.057, z = 123.866, rot = 8 }, -- Home Point #3
    { kind = 'rest', x = -164.845, y = -1.015, z = 13.366, rot = 67 }, -- Home Point #4
    { kind = 'rest', x = -167.767, y = -1.084, z = 12.534, rot = 21 }, -- Home Point #4
    { kind = 'rest', x = -167.099, y = -1.109, z = 10.890, rot = 254 }, -- Home Point #4
    { kind = 'rest', x = -163.187, y = -1.044, z = 10.779, rot = 133 }, -- Home Point #4
    { kind = 'rest', x = -161.766, y = -1.000, z = 13.780, rot = 99 }, -- Home Point #4
    { kind = 'rest', x = -161.376, y = -1.023, z = 10.322, rot = 136 }, -- Home Point #4
    { kind = 'idle', x = 96.290, y = 0.000, z = 111.231, rot = 212 }, -- Valderotaux
    { kind = 'idle', x = 94.447, y = 0.000, z = 112.327, rot = 239 }, -- Valderotaux
    { kind = 'idle', x = 97.463, y = 0.000, z = 115.917, rot = 62 }, -- Valderotaux
}
spots[231] =
{
    { kind = 'rest', x = -180.924, y = 4.000, z = 70.825, rot = 250 }, -- Home Point #1
    { kind = 'rest', x = -176.881, y = 4.000, z = 69.423, rot = 168 }, -- Home Point #1
    { kind = 'rest', x = -176.079, y = 4.000, z = 71.520, rot = 123 }, -- Home Point #1
    { kind = 'rest', x = -175.168, y = 4.000, z = 74.154, rot = 96 }, -- Home Point #1
    { kind = 'rest', x = -174.308, y = 4.000, z = 72.577, rot = 115 }, -- Home Point #1
    { kind = 'rest', x = -180.836, y = 4.000, z = 72.805, rot = 21 }, -- Home Point #1
    { kind = 'rest', x = 6.494, y = -0.181, z = 97.337, rot = 24 }, -- Home Point #2
    { kind = 'rest', x = 8.421, y = -0.137, z = 93.327, rot = 223 }, -- Home Point #2
    { kind = 'rest', x = 11.197, y = -0.119, z = 93.141, rot = 169 }, -- Home Point #2
    { kind = 'rest', x = 13.110, y = -0.111, z = 96.243, rot = 113 }, -- Home Point #2
    { kind = 'rest', x = 6.325, y = -0.134, z = 93.390, rot = 239 }, -- Home Point #2
    { kind = 'rest', x = 14.126, y = -0.084, z = 93.800, rot = 140 }, -- Home Point #2
    { kind = 'rest', x = 71.882, y = -0.045, z = 11.213, rot = 105 }, -- Home Point #3
    { kind = 'rest', x = 68.202, y = -0.004, z = 11.870, rot = 33 }, -- Home Point #3
    { kind = 'rest', x = 67.704, y = -0.000, z = 9.839, rot = 253 }, -- Home Point #3
    { kind = 'rest', x = 68.982, y = -0.000, z = 14.224, rot = 54 }, -- Home Point #3
    { kind = 'rest', x = 72.751, y = -0.040, z = 13.255, rot = 93 }, -- Home Point #3
    { kind = 'rest', x = 68.659, y = -0.000, z = 8.163, rot = 218 }, -- Home Point #3
    { kind = 'rest', x = -129.178, y = 12.000, z = 193.781, rot = 141 }, -- Home Point #4
    { kind = 'rest', x = -133.204, y = 12.000, z = 197.077, rot = 60 }, -- Home Point #4
    { kind = 'rest', x = -135.172, y = 12.000, z = 193.810, rot = 236 }, -- Home Point #4
    { kind = 'rest', x = -130.945, y = 12.000, z = 194.542, rot = 137 }, -- Home Point #4
    { kind = 'rest', x = -136.740, y = 12.000, z = 197.308, rot = 23 }, -- Home Point #4
    { kind = 'rest', x = -131.540, y = 12.000, z = 196.961, rot = 90 }, -- Home Point #4
    { kind = 'idle', x = -2.277, y = -0.000, z = -9.079, rot = 108 }, -- Nonterene
    { kind = 'idle', x = -3.583, y = -0.000, z = -7.487, rot = 90 }, -- Nonterene
    { kind = 'idle', x = -178.968, y = 4.000, z = 283.633, rot = 15 }, -- Chaupire
    { kind = 'idle', x = -176.085, y = 4.000, z = 283.322, rot = 30 }, -- Chaupire
    { kind = 'idle', x = -250.652, y = 7.000, z = 43.560, rot = 26 }, -- Achantere, T.K.
    { kind = 'idle', x = -246.592, y = 7.289, z = 43.546, rot = 73 }, -- Achantere, T.K.
    { kind = 'idle', x = 147.550, y = -0.000, z = 137.013, rot = 142 }, -- Fittesegat
    { kind = 'idle', x = 146.315, y = -0.000, z = 135.447, rot = 166 }, -- Fittesegat
    { kind = 'idle', x = -124.388, y = 7.849, z = 136.964, rot = 45 }, -- Aivedoir
    { kind = 'idle', x = -122.356, y = 7.595, z = 137.792, rot = 73 }, -- Aivedoir
    { kind = 'idle', x = 129.735, y = -0.000, z = -1.016, rot = 19 }, -- Pulloie
    { kind = 'idle', x = 130.659, y = -0.000, z = -6.508, rot = 213 }, -- Pulloie
    { kind = 'idle', x = 0.493, y = -0.283, z = 100.758, rot = 17 }, -- Bacherume
    { kind = 'idle', x = 5.310, y = -0.162, z = 95.925, rot = 182 }, -- Bacherume
    { kind = 'idle', x = -99.317, y = -2.200, z = 38.082, rot = 239 }, -- Justi
    { kind = 'idle', x = -98.636, y = -2.200, z = 41.126, rot = 38 }, -- Justi
    { kind = 'idle', x = 64.025, y = -0.000, z = 34.970, rot = 177 }, -- Madaline
    { kind = 'idle', x = 59.777, y = -0.000, z = 38.968, rot = 246 }, -- Madaline
    { kind = 'idle', x = -125.617, y = 12.000, z = 221.898, rot = 22 }, -- Synergy Engineer
    { kind = 'idle', x = -123.426, y = 12.000, z = 220.977, rot = 28 }, -- Synergy Engineer
    { kind = 'idle', x = -197.321, y = 4.000, z = 162.185, rot = 2 }, -- Doggomehr
    { kind = 'idle', x = -195.345, y = 4.000, z = 159.409, rot = 212 }, -- Doggomehr
    { kind = 'idle', x = -230.103, y = -4.000, z = 107.471, rot = 121 }, -- Dapraugeant
    { kind = 'idle', x = -229.860, y = -4.000, z = 104.951, rot = 151 }, -- Dapraugeant
    { kind = 'idle', x = 100.869, y = 1.664, z = 93.481, rot = 19 }, -- Esqualea
    { kind = 'idle', x = 106.150, y = 1.365, z = 93.793, rot = 82 }, -- Esqualea
    { kind = 'idle', x = -154.526, y = -5.000, z = 46.264, rot = 170 }, -- Boncort
    { kind = 'idle', x = -151.601, y = -5.000, z = 49.619, rot = 124 }, -- Boncort
    { kind = 'idle', x = 48.452, y = -2.000, z = -12.290, rot = 59 }, -- Shakir
    { kind = 'idle', x = 51.608, y = -2.000, z = -13.741, rot = 94 }, -- Shakir
    { kind = 'idle', x = -49.032, y = -0.000, z = 74.233, rot = 213 }, -- Phairupegiont
    { kind = 'idle', x = -45.716, y = -0.000, z = 74.634, rot = 184 }, -- Phairupegiont
    { kind = 'idle', x = -53.628, y = -0.000, z = 17.740, rot = 21 }, -- Pontaudarme
    { kind = 'idle', x = -48.417, y = -0.000, z = 19.391, rot = 99 }, -- Pontaudarme
    { kind = 'idle', x = 6.663, y = 0.600, z = 49.519, rot = 115 }, -- Antonian
    { kind = 'idle', x = 5.328, y = 0.600, z = 45.378, rot = 178 }, -- Antonian
    { kind = 'idle', x = -187.740, y = 1.800, z = 210.291, rot = 32 }, -- Tavourine
    { kind = 'idle', x = -185.354, y = 1.800, z = 210.515, rot = 70 }, -- Tavourine
    { kind = 'idle', x = -191.410, y = -0.354, z = 108.895, rot = 244 }, -- Gulmama
    { kind = 'idle', x = -189.799, y = -0.000, z = 107.475, rot = 221 }, -- Gulmama
    { kind = 'idle', x = -125.789, y = -0.200, z = 76.894, rot = 218 }, -- Kuu Mohzolhi
    { kind = 'idle', x = -126.102, y = -0.046, z = 79.932, rot = 249 }, -- Kuu Mohzolhi
    { kind = 'idle', x = -128.625, y = 12.000, z = 259.994, rot = 216 }, -- Pepigort
    { kind = 'idle', x = -128.731, y = 12.000, z = 265.793, rot = 40 }, -- Pepigort
    { kind = 'idle', x = -124.406, y = -0.000, z = 179.286, rot = 127 }, -- Maurinne
    { kind = 'idle', x = -124.860, y = -0.000, z = 181.987, rot = 92 }, -- Maurinne
    { kind = 'idle', x = 87.950, y = -0.000, z = 5.802, rot = 189 }, -- Icoua
    { kind = 'idle', x = 83.573, y = -0.000, z = 9.624, rot = 4 }, -- Icoua
    { kind = 'idle', x = -158.935, y = -0.000, z = 134.170, rot = 166 }, -- Secodiand
    { kind = 'idle', x = -160.823, y = -0.000, z = 134.285, rot = 188 }, -- Secodiand
    { kind = 'idle', x = -48.836, y = -2.000, z = -15.802, rot = 46 }, -- Ishwar
    { kind = 'idle', x = -43.745, y = -2.000, z = -16.411, rot = 97 }, -- Ishwar
    { kind = 'idle', x = -220.289, y = 8.000, z = 56.097, rot = 208 }, -- Pirvidiauce
    { kind = 'idle', x = -220.588, y = 8.000, z = 61.501, rot = 16 }, -- Pirvidiauce
    { kind = 'idle', x = 35.619, y = -0.000, z = 56.763, rot = 186 }, -- Maloquedil
    { kind = 'idle', x = 33.307, y = -0.000, z = 61.732, rot = 27 }, -- Maloquedil
    { kind = 'idle', x = -158.886, y = -0.028, z = 92.214, rot = 102 }, -- Taurette
    { kind = 'idle', x = -159.456, y = -0.121, z = 88.868, rot = 146 }, -- Taurette
    { kind = 'idle', x = -161.791, y = 11.861, z = 257.988, rot = 41 }, -- Guilberdrier
    { kind = 'idle', x = -156.413, y = 12.000, z = 254.130, rot = 123 }, -- Guilberdrier
    { kind = 'idle', x = 27.628, y = -0.023, z = 32.866, rot = 53 }, -- Shomo Pochachilo
    { kind = 'idle', x = 30.897, y = -0.000, z = 32.824, rot = 94 }, -- Shomo Pochachilo
    { kind = 'idle', x = -58.502, y = -0.000, z = 57.352, rot = 96 }, -- Eugballion
    { kind = 'idle', x = -63.089, y = -0.000, z = 51.437, rot = 210 }, -- Eugballion
    { kind = 'idle', x = 57.352, y = -0.000, z = 13.649, rot = 109 }, -- Pursuivant
    { kind = 'idle', x = 54.775, y = -0.000, z = 13.784, rot = 80 }, -- Pursuivant
    { kind = 'idle', x = -140.999, y = -0.000, z = 105.629, rot = 245 }, -- Fantarviont
    { kind = 'idle', x = -141.429, y = -0.000, z = 107.189, rot = 14 }, -- Fantarviont
    { kind = 'idle', x = -16.678, y = -0.037, z = 84.846, rot = 110 }, -- Anieuvansand
    { kind = 'idle', x = -18.888, y = -0.000, z = 87.274, rot = 61 }, -- Anieuvansand
    { kind = 'idle', x = -94.757, y = -0.000, z = 65.934, rot = 159 }, -- Belgidiveau
    { kind = 'idle', x = -95.897, y = -0.000, z = 67.710, rot = 152 }, -- Belgidiveau
    { kind = 'idle', x = -167.619, y = -0.177, z = 225.674, rot = 242 }, -- Bertenont
    { kind = 'idle', x = -168.583, y = -0.074, z = 227.174, rot = 9 }, -- Bertenont
    { kind = 'idle', x = -171.876, y = -0.000, z = 182.975, rot = 124 }, -- Mulaujeant
    { kind = 'idle', x = -174.566, y = -0.000, z = 180.427, rot = 162 }, -- Mulaujeant
    { kind = 'idle', x = 27.701, y = -0.000, z = 82.861, rot = 205 }, -- Trisvain
    { kind = 'idle', x = 25.668, y = -0.000, z = 80.562, rot = 215 }, -- Trisvain
    { kind = 'idle', x = -231.262, y = 8.000, z = 21.959, rot = 236 }, -- Excenmille
    { kind = 'idle', x = -230.743, y = 8.000, z = 24.864, rot = 38 }, -- Excenmille
}
spots[232] =
{
    { kind = 'ah', x = 3.947, y = -8.195, z = -149.797, rot = 89 }, -- Auction Counter
    { kind = 'ah', x = 2.505, y = -8.191, z = -148.671, rot = 57 }, -- Auction Counter
    { kind = 'ah', x = -16.882, y = -8.185, z = -149.878, rot = 25 }, -- Auction Counter
    { kind = 'ah', x = -14.407, y = -8.177, z = -148.490, rot = 72 }, -- Auction Counter
    { kind = 'ah', x = -8.458, y = -13.177, z = -157.908, rot = 94 }, -- Auction Counter
    { kind = 'ah', x = -11.777, y = -13.163, z = -157.502, rot = 35 }, -- Auction Counter
    { kind = 'ah', x = -10.021, y = -13.164, z = -157.288, rot = 64 }, -- Auction Counter
    { kind = 'ah', x = -3.091, y = -13.170, z = -157.330, rot = 79 }, -- Auction Counter
    { kind = 'ah', x = -5.122, y = -13.161, z = -156.958, rot = 47 }, -- Auction Counter
    { kind = 'rest', x = -37.359, y = -3.995, z = -58.880, rot = 70 }, -- Home Point #1
    { kind = 'rest', x = -36.305, y = -4.003, z = -64.193, rot = 153 }, -- Home Point #1
    { kind = 'rest', x = -39.985, y = -4.017, z = -62.172, rot = 16 }, -- Home Point #1
    { kind = 'rest', x = -40.699, y = -4.050, z = -59.906, rot = 35 }, -- Home Point #1
    { kind = 'rest', x = -38.735, y = -4.011, z = -65.962, rot = 202 }, -- Home Point #1
    { kind = 'rest', x = -42.328, y = -3.997, z = -63.814, rot = 248 }, -- Home Point #1
    { kind = 'rest', x = 51.217, y = -12.145, z = -108.061, rot = 159 }, -- Home Point #2
    { kind = 'rest', x = 49.267, y = -12.099, z = -106.394, rot = 162 }, -- Home Point #2
    { kind = 'rest', x = 46.828, y = -12.044, z = -106.566, rot = 218 }, -- Home Point #2
    { kind = 'rest', x = 47.475, y = -12.063, z = -109.245, rot = 197 }, -- Home Point #2
    { kind = 'rest', x = 46.257, y = -12.028, z = -103.641, rot = 27 }, -- Home Point #2
    { kind = 'rest', x = 50.180, y = -12.121, z = -103.244, rot = 100 }, -- Home Point #2
    { kind = 'rest', x = -8.116, y = -13.037, z = -150.608, rot = 245 }, -- Home Point #3
    { kind = 'rest', x = -3.985, y = -13.035, z = -150.480, rot = 138 }, -- Home Point #3
    { kind = 'rest', x = -5.702, y = -13.070, z = -152.234, rot = 187 }, -- Home Point #3
    { kind = 'rest', x = -3.623, y = -13.078, z = -152.667, rot = 162 }, -- Home Point #3
    { kind = 'rest', x = -6.329, y = -13.110, z = -154.316, rot = 195 }, -- Home Point #3
    { kind = 'rest', x = -10.092, y = -13.037, z = -150.676, rot = 249 }, -- Home Point #3
    { kind = 'idle', x = -109.341, y = -8.528, z = -126.776, rot = 241 }, -- Avandale
    { kind = 'idle', x = -106.214, y = -8.189, z = -123.228, rot = 51 }, -- Avandale
    { kind = 'idle', x = 80.803, y = -16.092, z = -129.995, rot = 69 }, -- Phersula
    { kind = 'idle', x = 80.377, y = -16.152, z = -131.882, rot = 65 }, -- Phersula
    { kind = 'idle', x = -38.288, y = -7.677, z = 44.984, rot = 59 }, -- Auvare
    { kind = 'idle', x = -41.193, y = -8.069, z = 41.422, rot = 6 }, -- Auvare
    { kind = 'idle', x = -1.091, y = -3.995, z = -69.022, rot = 198 }, -- Callort
    { kind = 'idle', x = 1.729, y = -3.995, z = -67.182, rot = 158 }, -- Callort
    { kind = 'idle', x = -4.081, y = -13.121, z = -154.812, rot = 97 }, -- Apstaule
    { kind = 'idle', x = -7.887, y = -13.127, z = -155.262, rot = 48 }, -- Apstaule
    { kind = 'idle', x = -70.215, y = -5.465, z = -30.807, rot = 70 }, -- Nogelle
    { kind = 'idle', x = -69.983, y = -5.471, z = -36.953, rot = 187 }, -- Nogelle
    { kind = 'idle', x = 70.540, y = -7.995, z = -74.797, rot = 146 }, -- Regine
    { kind = 'idle', x = 66.548, y = -7.995, z = -75.433, rot = 225 }, -- Regine
    { kind = 'idle', x = -58.969, y = -4.182, z = -86.712, rot = 209 }, -- Patolle
    { kind = 'idle', x = -56.685, y = -4.352, z = -86.613, rot = 176 }, -- Patolle
    { kind = 'idle', x = -31.684, y = -7.995, z = -1.579, rot = 3 }, -- Milva
    { kind = 'idle', x = -31.323, y = -7.995, z = 0.141, rot = 19 }, -- Milva
    { kind = 'idle', x = -18.428, y = -3.995, z = -105.974, rot = 118 }, -- Portaure
    { kind = 'idle', x = -19.443, y = -3.995, z = -108.726, rot = 154 }, -- Portaure
    { kind = 'idle', x = 46.373, y = -12.055, z = -112.624, rot = 180 }, -- Noquerelle
    { kind = 'idle', x = 49.469, y = -12.106, z = -108.261, rot = 118 }, -- Noquerelle
    { kind = 'idle', x = 32.882, y = -0.995, z = -45.825, rot = 255 }, -- Jaireto
    { kind = 'idle', x = 40.331, y = -0.995, z = -46.312, rot = 133 }, -- Jaireto
    { kind = 'idle', x = -38.504, y = -3.995, z = -49.453, rot = 52 }, -- Pomilla
    { kind = 'idle', x = -41.577, y = -4.065, z = -51.597, rot = 17 }, -- Pomilla
    { kind = 'idle', x = -85.960, y = -4.503, z = -103.213, rot = 224 }, -- Teilsa
    { kind = 'idle', x = -84.573, y = -4.118, z = -98.885, rot = 45 }, -- Teilsa
    { kind = 'idle', x = 25.941, y = -4.168, z = -78.261, rot = 219 }, -- Eaugouint
    { kind = 'idle', x = 23.937, y = -4.104, z = -73.419, rot = 12 }, -- Eaugouint
    { kind = 'idle', x = 1.284, y = -7.995, z = -123.547, rot = 142 }, -- Arminibit
    { kind = 'idle', x = 2.287, y = -7.995, z = -119.725, rot = 96 }, -- Arminibit
    { kind = 'idle', x = -51.019, y = -7.995, z = 22.683, rot = 76 }, -- Fiva
    { kind = 'idle', x = -53.267, y = -8.008, z = 18.045, rot = 221 }, -- Fiva
    { kind = 'idle', x = -19.923, y = -8.195, z = 25.306, rot = 237 }, -- Anton
    { kind = 'idle', x = -19.307, y = -8.195, z = 29.955, rot = 45 }, -- Anton
    { kind = 'idle', x = -16.612, y = -1.995, z = -44.986, rot = 233 }, -- Gallijaux
    { kind = 'idle', x = -14.829, y = -1.995, z = -46.678, rot = 194 }, -- Gallijaux
    { kind = 'idle', x = -21.094, y = -4.004, z = -78.515, rot = 208 }, -- Brifalien
    { kind = 'idle', x = -17.897, y = -3.995, z = -71.701, rot = 85 }, -- Brifalien
    { kind = 'idle', x = -38.714, y = -4.195, z = -93.912, rot = 231 }, -- Synergy Engineer
    { kind = 'idle', x = -33.691, y = -4.180, z = -93.988, rot = 157 }, -- Synergy Engineer
    { kind = 'idle', x = -18.458, y = -8.151, z = -132.199, rot = 181 }, -- Sheridan
    { kind = 'idle', x = -20.227, y = -8.144, z = -132.390, rot = 208 }, -- Sheridan
    { kind = 'idle', x = -25.110, y = -8.122, z = -148.859, rot = 252 }, -- Maunadolace
    { kind = 'idle', x = -18.865, y = -8.144, z = -149.004, rot = 132 }, -- Maunadolace
    { kind = 'idle', x = -42.019, y = -8.154, z = -8.120, rot = 63 }, -- Liloune
    { kind = 'idle', x = -45.160, y = -8.067, z = -11.492, rot = 4 }, -- Liloune
    { kind = 'idle', x = -66.230, y = -3.995, z = -112.567, rot = 137 }, -- Rielle
    { kind = 'idle', x = -71.592, y = -4.094, z = -107.760, rot = 47 }, -- Rielle
    { kind = 'idle', x = -0.228, y = -3.995, z = -83.203, rot = 213 }, -- Miene
    { kind = 'idle', x = -1.189, y = -3.995, z = -85.825, rot = 209 }, -- Miene
    { kind = 'idle', x = -62.416, y = -4.588, z = -38.049, rot = 28 }, -- Raqtibahl
    { kind = 'idle', x = -61.574, y = -4.560, z = -41.120, rot = 0 }, -- Raqtibahl
    { kind = 'idle', x = -34.390, y = -3.998, z = -64.787, rot = 23 }, -- Bricorsant
    { kind = 'idle', x = -32.401, y = -4.024, z = -68.723, rot = 212 }, -- Bricorsant
    { kind = 'idle', x = -25.316, y = -8.145, z = 13.631, rot = 0 }, -- Leonora
    { kind = 'idle', x = -18.609, y = -8.131, z = 14.384, rot = 121 }, -- Leonora
    { kind = 'idle', x = -15.558, y = -14.195, z = -97.201, rot = 230 }, -- Prietta
    { kind = 'idle', x = -14.243, y = -14.166, z = -99.428, rot = 197 }, -- Prietta
    { kind = 'idle', x = 68.795, y = -16.195, z = -128.444, rot = 85 }, -- A.M.A.N. Liaison
    { kind = 'idle', x = 68.922, y = -16.576, z = -134.514, rot = 163 }, -- A.M.A.N. Liaison
    { kind = 'idle', x = -71.102, y = -4.049, z = -100.990, rot = 212 }, -- Laucimercen
    { kind = 'idle', x = -65.514, y = -3.995, z = -99.475, rot = 137 }, -- Laucimercen
    { kind = 'idle', x = -44.742, y = -4.096, z = -61.563, rot = 102 }, -- Nimia
    { kind = 'idle', x = -45.434, y = -4.161, z = -58.541, rot = 73 }, -- Nimia
    { kind = 'idle', x = -95.716, y = -8.319, z = -120.251, rot = 183 }, -- Marquie
    { kind = 'idle', x = -97.994, y = -8.187, z = -120.580, rot = 208 }, -- Marquie
    { kind = 'idle', x = 1.036, y = -8.088, z = -144.853, rot = 67 }, -- Gournaie
    { kind = 'idle', x = 4.490, y = -8.097, z = -145.044, rot = 99 }, -- Gournaie
    { kind = 'idle', x = 18.740, y = -4.029, z = -70.063, rot = 214 }, -- Altiret
    { kind = 'idle', x = 21.114, y = -4.045, z = -70.038, rot = 193 }, -- Altiret
    { kind = 'idle', x = 56.446, y = -12.229, z = -106.041, rot = 56 }, -- Coribalgeant
    { kind = 'idle', x = 54.799, y = -12.195, z = -105.565, rot = 39 }, -- Coribalgeant
    { kind = 'idle', x = -44.000, y = -4.188, z = -80.915, rot = 122 }, -- Crilde
    { kind = 'idle', x = -46.394, y = -4.443, z = -78.673, rot = 69 }, -- Crilde
    { kind = 'idle', x = -64.300, y = -5.304, z = -30.796, rot = 246 }, -- Perdiouvilet
    { kind = 'idle', x = -61.295, y = -4.553, z = -32.872, rot = 210 }, -- Perdiouvilet
    { kind = 'idle', x = -92.332, y = -8.145, z = -123.750, rot = 92 }, -- Coullave
    { kind = 'idle', x = -98.368, y = -8.090, z = -126.130, rot = 14 }, -- Coullave
}

return spots

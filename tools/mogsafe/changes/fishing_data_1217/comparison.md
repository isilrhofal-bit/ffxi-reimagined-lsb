# Fishing data against retail, 2026-12-17

Written by fishing_data.py tables from snapshots/ (1122 minigame groups, 1195 stamina groups).
Before is LSB 67de817482; after is this change. Each row names the first cast (lens_url) of the catch.

## 1. arrow_regen (what a wrong arrow heals)

Groups of casts by rule; a group fits when the formula gives the value retail sent.

| catch | rule | casts | fit before | fit after |
|---|---|---|---|---|
| fish or item | x10 | 17626 | 17139 | 17626 |
| fish or item | keen sense (x7) | 1473 | 1450 | 1473 |
| unknown fish | x10 | 11635 | 11459 | 11635 |
| unknown fish | keen sense (x7) | 159 | 158 | 159 |
| monster | x10 | 5482 | 5482 | 5482 |

Before counts LSB's keen-sense 0.7 (fishingutils.cpp FishingCheck), which already gave x7: the 0.7 groups of the bug row are all keen-sense casts.
An unknown fish fits when one of the rod's two recoveries gives the value.

Recovery per rod, from every legendary and non-legendary catch with a known fish:

| rod | fish_recovery | lgd_recovery (after) | legendary casts | first cast |
|---|---|---|---|---|
| 17011 Ebisu Fishing Rod | 50 | 75 | 434 | https://lens.sruon.dev/c/8fzunW_b7wEd#packet=8185 |
| 17386 Lu Shang's Fishing Rod | 100 | 80 | 73 | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=28596 |
| 19320 Lu Shang's Fishing Rod +1 | 100 | 80 | 3 | https://lens.sruon.dev/c/7uK0rvjiGKer#packet=29427 |
| 19321 Ebisu Fishing Rod +1 | 50 | 75 | 0 | no retail cast |

## 2. fishing_fish rows: legendary, difficulty, size, base_delay, base_move

Every fishing_fish row with a retail cast. Retail columns are the values that fit every cast (a range where the cap of 15 hides the exact value).

| fish | casts | legendary | difficulty LSB / retail | size LSB / retail | delay LSB / retail | move LSB / retail | after | first cast |
|---|---|---|---|---|---|---|---|---|
| 90 Rusty Bucket | 15 | 0 | 19 / 19 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=11548 |
| 591 Ripped cap | 1 | 0 | 36 / 36 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/xlQpC7Mz3Y_F#packet=5256 |
| 624 Pamtam Kelp | 44 | 0 | 24 / 24 | small / small | 13 / 13 | 2 / 2 | same | https://lens.sruon.dev/c/0MxrCKkld2wb#packet=193 |
| 688 Arrowwood Log | 31 | 0 | 18 / 18 | large / large | 14 / 14, 15 | 3 / 3 | same | https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=10999 |
| 1135 Norg Shell | 1 | 0 | 31 / 31 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=61071 |
| 2216 Lamp Marimo | 4 | 0 | 26 / 26 | small / small | 13 / 13-15 | 2 / 0 | base_move 0 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=675099 |
| 2341 Hydrogauge | 1 | 0 | 25 / 35 | small / small | 13 / 13-15 | 2 / 2 | difficulty 35 | https://lens.sruon.dev/c/VO4l-W1VK5zC#packet=8455 |
| 4288 Zebra Eel | 1 | 0 | 32 / 32 | small / small | 10 / 10 | 10 / 12 | base_move 12 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=437942 |
| 4289 Forest Carp | 2 | 0 | 11 / 11 | small / small | 9 / 4 | 11 / 11 | base_delay 4 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=683975 |
| 4291 Sandfish | 5 | 0 | 36 / 36 | small / small | 3 / 3 | 10 / 9, 10 | same | https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=75510 |
| 4304 Grimmonite | 14 | 0 | 31 / 31 | large / large | 8 / 8 | 7 / 7 | same | https://lens.sruon.dev/c/2fYVqjX6YmWo#packet=10121 |
| 4305 Ryugu Titan | 10 | 1 | 48 / 48 | large / large | 1 / 1 | 15 / 15 | same | https://lens.sruon.dev/c/8fzunW_b7wEd#packet=8185 |
| 4306 Giant Donko | 5 | 0 | 17 / 17 | large / large | 14 / 14, 15 | 8 / 8 | same | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=10194 |
| 4307 Jungle Catfish | 603 | 0 | 26 / 26 | large / large | 9 / 6 | 11 / 12 | base_delay 6, base_move 12 | https://lens.sruon.dev/c/165zpf3-vA4N#packet=6958 |
| 4308 Giant Chirai | 4 | 1 | 25 / 25 | large / large | 4 / 4 | 15 / 15 | same | https://lens.sruon.dev/c/mqVHdOWk_6iI#packet=10157 |
| 4309 Cave Cherax | 182 | 1 | 36 / 36 | large / large | 7 / 7 | 4 / 4 | same | https://lens.sruon.dev/c/GM76t28r8MBi#packet=100943 |
| 4313 Blindfish | 35 | 0 | 18 / 18 | small / small | 6 / 6 | 8 / 8 | same | https://lens.sruon.dev/c/Rjoayk6rdivw#packet=10477 |
| 4314 Bibikibo | 3 | 0 | 22 / 22 | small / small | 12 / 12 | 3 / 3 | same | https://lens.sruon.dev/c/l-xtRmcy_9Vx#packet=29110 |
| 4315 Lungfish | 3 | 0 | 16 / 16 | small / small | 4 / 2, 4 | 8 / 6, 8 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=30409 |
| 4316 Armored Pisces | 205 | 0 -> 1 | 22 / 22 | large / large | 9 / 5 | 12 / 13 | legendary 1, base_delay 5, base_move 13 | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=59784 |
| 4317 Trilobite | 1 | 0 | 27 / 27 | small / small | 5 / 5 | 6 / 6 | same | https://lens.sruon.dev/c/l-xtRmcy_9Vx#packet=32243 |
| 4318 Bibiki Urchin | 2 | 0 | 20 / 20 | small / small | 13 / 13-15 | 1 / 0 | base_move 0 | https://lens.sruon.dev/c/l-xtRmcy_9Vx#packet=19703 |
| 4319 Tricorn | 2 | 1 | 38 / 38 | large / large | 11 / 14, 15 | 9 / 5 | base_delay 14, base_move 5 | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=23892 |
| 4354 Shining Trout | 131 | 0 | 16 / 16 | small / small | 5 / 5 | 11 / 11 | same | https://lens.sruon.dev/c/grJz8y4Itcsw#packet=10179 |
| 4360 Bastore Sardine | 255 | 0 | 21 / 21 | small / small | 11 / 11 | 6 / 6 | same | https://lens.sruon.dev/c/KSgOLiZ8OSyz#packet=12055 |
| 4361 Nebimonite | 678 | 0 | 30 / 30 | small / small | 9 / 9 | 5 / 5 | same | https://lens.sruon.dev/c/1c23RxUkI85v#packet=317830 |
| 4379 Cheval Salmon | 92 | 0 | 21 / 21 | small / small | 7 / 7 | 7 / 7 | same | https://lens.sruon.dev/c/grJz8y4Itcsw#packet=10812 |
| 4383 Gold Lobster | 14 | 0 | 35 / 35 | small / small | 4 / 4 | 3 / 3 | same | https://lens.sruon.dev/c/8DSt05MWqH2U#packet=1015 |
| 4384 Black Sole | 1965 | 0 | 33 / 33 | small / small | 5 / 5 | 11 / 11 | same | https://lens.sruon.dev/c/27QlYjHrNFXC#packet=2227440 |
| 4385 Zafmlug Bass | 32 | 0 | 27 / 27 | small / small | 6 / 6 | 7 / 7 | same | https://lens.sruon.dev/c/UCZKQcVOSisj#packet=101363 |
| 4399 Bluetail | 372 | 0 | 24 / 24 | small / small | 4 / 4 | 12 / 12 | same | https://lens.sruon.dev/c/5dG3i0d_YZC8#packet=100261 |
| 4401 Moat Carp | 1540 | 0 | 16 / 16 | small / small | 10 / 10 | 9 / 9 | same | https://lens.sruon.dev/c/1Z4Wc6IB-RMD#packet=11253 |
| 4402 Red Terrapin | 13 | 0 | 28 / 28 | small / small | 8 / 8 | 5 / 5 | same | https://lens.sruon.dev/c/brSsWCqCPjdD#packet=11385 |
| 4403 Yellow Globe | 40 | 0 | 17 / 17 | small / small | 8 / 8 | 8 / 8 | same | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=32360 |
| 4426 Tricolored Carp | 999 | 0 | 19 / 19 | small / small | 12 / 12 | 12 / 12 | same | https://lens.sruon.dev/c/3UaINixCIGZ0#packet=10164 |
| 4427 Gold Carp | 334 | 0 | 18 / 18 | small / small | 10 / 10 | 14 / 14, 15 | same | https://lens.sruon.dev/c/3UaINixCIGZ0#packet=10571 |
| 4428 Dark Bass | 63 | 0 | 23 / 23 | small / small | 7 / 7 | 8 / 8 | same | https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=10177 |
| 4429 Black Eel | 38 | 0 | 24 / 24 | small / small | 5 / 5 | 8 / 8 | same | https://lens.sruon.dev/c/NEd2RCDRa3zZ#packet=19568 |
| 4443 Cobalt Jellyfish | 38 | 0 | 28 / 28 | small / small | 13 / 13-15 | 0 / 0 | same | https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=49484 |
| 4451 Silver Shark | 29 | 0 | 35 / 35 | small / small | 3 / 3 | 9 / 9 | same | https://lens.sruon.dev/c/Ajegk6qh4S0W#packet=6436 |
| 4454 Emperor Fish | 3 | 0 | 36 / 36 | large / large | 4 / 2, 4 | 13 / 11, 13 | same | https://lens.sruon.dev/c/AI24UClSHH_8#packet=13992 |
| 4461 Bastore Bream | 182 | 0 | 31 / 31 | small / small | 7 / 7 | 9 / 9 | same | https://lens.sruon.dev/c/2fYVqjX6YmWo#packet=12454 |
| 4463 Takitaro | 2 | 1 | 18 / 18 | large / large | 3 / 3 | 14 / 14 | same | https://lens.sruon.dev/c/B5vsmzvr1AmT#packet=3732 |
| 4464 Pipira | 23 | 0 | 11 / 11 | small / small | 6 / 6 | 14 / 14, 15 | same | https://lens.sruon.dev/c/VidSX3USl2hJ#packet=10827 |
| 4469 Giant Catfish | 1 | 0 | 13 / 13 | large / large | 6 / 6 | 12 / 12 | same | https://lens.sruon.dev/c/zkGw0duja_3C#packet=59134 |
| 4470 Icefish | 1522 | 0 | 38 / 38 | small / small | 11 / 3 | 7 / 9 | base_delay 3, base_move 9 | https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=10055 |
| 4471 Bladefish | 14 | 0 | 21 / 21 | large / large | 6 / 6 | 12 / 12 | same | https://lens.sruon.dev/c/_ITMADQhXWTQ#packet=14148 |
| 4472 Crayfish | 513 | 0 | 24 / 24 | small / small | 13 / 13 | 6 / 6 | same | https://lens.sruon.dev/c/1Z4Wc6IB-RMD#packet=10657 |
| 4473 Crescent Fish | 13 | 0 | 28 / 28 | small / small | 7 / 7 | 8 / 8 | same | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=11463 |
| 4474 Gigant Squid | 4 | 0 | 43 / 43 | large / large | 7 / 6 | 13 / 10 | base_delay 6, base_move 10 | https://lens.sruon.dev/c/HN7rSg7td8Fa#packet=83227 |
| 4475 Sea Zombie | 10 | 1 | 39 / 39 | large / large | 3 / 3 | 15 / 15 | same | https://lens.sruon.dev/c/OG05852ewsV1#packet=13469 |
| 4476 Titanictus | 11 | 1 | 28 / 28 | large / large | 3 / 5 | 12 / 14 | base_delay 5, base_move 14 | https://lens.sruon.dev/c/Ajegk6qh4S0W#packet=6243 |
| 4477 Gavial Fish | 991 | 0 | 30 / 30 | large / large | 14 / 14, 15 | 15 / 15 | same | https://lens.sruon.dev/c/7L7PbiQJyutk#packet=100034 |
| 4478 Three-Eyed Fish | 2 | 0 | 22 / 22 | large / large | 10 / 10 | 10 / 9 | base_move 9 | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=81877 |
| 4479 Bhefhel Marlin | 31 | 0 | 20 / 20 | large / large | 10 / 6 | 11 / 15 | base_delay 6, base_move 15 | https://lens.sruon.dev/c/4reFMKcaFauR#packet=280 |
| 4480 Gugru Tuna | 22 | 0 | 16 / 16 | large / large | 6 / 6 | 13 / 13 | same | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=31244 |
| 4481 Ogre Eel | 31 | 0 | 29 / 29 | small / small | 13 / 13-15 | 11 / 11 | same | https://lens.sruon.dev/c/8DSt05MWqH2U#packet=13006 |
| 4482 Nosteau Herring | 187 | 0 | 21 / 21 | small / small | 7 / 7 | 8 / 8 | same | https://lens.sruon.dev/c/DV9A6RMWCM2O#packet=1162 |
| 4483 Tiger Cod | 225 | 0 | 23 / 23 | small / small | 9 / 9 | 9 / 9 | same | https://lens.sruon.dev/c/DV9A6RMWCM2O#packet=12109 |
| 4484 Shall Shell | 46 | 0 | 27 / 27 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/jYsYAcTvifIT#packet=102752 |
| 4485 Noble Lady | 24 | 0 | 30 / 30 | small / small | 7 / 7 | 10 / 10 | same | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=31054 |
| 4500 Greedie | 314 | 0 | 10 / 10 | small / small | 7 / 7 | 14 / 14 | same | https://lens.sruon.dev/c/UCZKQcVOSisj#packet=10012 |
| 4501 Fat Greedie | 2 | 0 | 30 / 30 | small / small | 10 / 10 | 8 / 8 | same | https://lens.sruon.dev/c/_uBKuWmPJT57#packet=38721 |
| 4514 Quus | 144 | 0 | 12 / 12 | small / small | 7 / 6, 7 | 11 / 9-11 | same | https://lens.sruon.dev/c/KSgOLiZ8OSyz#packet=11255 |
| 4515 Copper Frog | 5 | 0 | 22 / 22 | small / small | 8 / 8 | 4 / 4 | same | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=48614 |
| 4528 Crystal Bass | 461 | 0 | 24 / 24 | small / small | 7 / 7 | 12 / 8 | base_move 8 | https://lens.sruon.dev/c/6Tvzdhs0XsG-#packet=10649 |
| 4579 Elshimo Newt | 759 | 0 | 26 / 26 | small / small | 8 / 5 | 11 / 9 | base_delay 5, base_move 9 | https://lens.sruon.dev/c/165zpf3-vA4N#packet=4199 |
| 4580 Coral Butterfly | 4 | 0 | 26 / 26 | small / small | 10 / 5 | 8 / 9 | base_delay 5, base_move 9 | https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=65431 |
| 5120 Titanic Sawfish | 2 | 1 | 39 / 39 | large / large | 6 / 6 | 13 / 15 | base_move 15 | https://lens.sruon.dev/c/KPnN11Max344#packet=506 |
| 5121 Moorish Idol | 12 | 0 | 18 / 18 | small / small | 6 / 6 | 11 / 11 | same | https://lens.sruon.dev/c/KSgOLiZ8OSyz#packet=16326 |
| 5125 Phanauet Newt | 26 | 0 | 13 / 13 | small / small | 10 / 10 | 11 / 11 | same | https://lens.sruon.dev/c/ZE6hHFqLdiHY#packet=2270 |
| 5126 Muddy Siredon | 39 | 0 | 23 / 23 | small / small | 12 / 12 | 11 / 11 | same | https://lens.sruon.dev/c/MMTvdVvY-jYR#packet=10244 |
| 5127 Gugrusaurus | 34 | 1 | 39 / 39 | large / large | 6 / 6 | 5 / 5 | same | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=28596 |
| 5128 Cone Calamary | 45 | 0 | 40 / 40 | small / small | 10 / 8-10 | 5 / 4, 5 | same | https://lens.sruon.dev/c/4reFMKcaFauR#packet=124 |
| 5129 Lik | 13 | 1 | 48 / 48 | large / large | 2 / 2 | 14 / 14 | same | https://lens.sruon.dev/c/B5vsmzvr1AmT#packet=11413 |
| 5130 Tavnazian Goby | 2 | 0 | 30 / 30 | small / small | 7 / 5, 7 | 8 / 6, 8 | same | https://lens.sruon.dev/c/w_VZZ-6xZ1wb#packet=8547 |
| 5131 Vongola Clam | 16 | 0 | 20 / 20 | small / small | 8 / 8 | 4 / 4 | same | https://lens.sruon.dev/c/jYsYAcTvifIT#packet=102536 |
| 5133 Pterygotus | 17 | 0 -> 1 | 28 / 28 | large / large | 8 / 8 | 7 / 7 | legendary 1 | https://lens.sruon.dev/c/7uK0rvjiGKer#packet=29427 |
| 5134 Mola Mola | 3 | 1 | 16 / 16 | large / large | 12 / 14, 15 | 12 / 12 | base_delay 14 | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=36027 |
| 5135 Rhinochimera | 996 | 0 | 17 / 17 | large / large | 5 / 6 | 14 / 15 | base_delay 6, base_move 15 | https://lens.sruon.dev/c/28uNyCCQa0ga#packet=10826 |
| 5136 Istavrit | 693 | 0 | 13 / 13 | large / large | 11 / 7 | 5 / 12 | base_delay 7, base_move 12 | https://lens.sruon.dev/c/3uxtgxsF6z1Y#packet=3759 |
| 5137 Turnabaligi | 1 | 0 -> 1 | 30 / 30 | large / large | 7 / 4 | 12 / 13 | legendary 1, base_delay 4, base_move 13 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=511049 |
| 5140 Kalkanbaligi | 13 | 1 | 19 / 19 | large / large | 6 / 6 | 12 / 12 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=708567 |
| 5141 Veydal Wrasse | 6 | 0 | 13 / 13 | large / large | 11 / 5 | 5 / 13 | base_delay 5, base_move 13 | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=30869 |
| 5329 Tarutaru Snare | 1 | 0 | 22 / 42 | small / small | 13 / 13-15 | 2 / 4 | difficulty 42, base_move 4 | https://lens.sruon.dev/c/9DoEz0lKARPP#packet=5286 |
| 5330 Mithra Snare | 2 | 0 | 22 / 42 | small / small | 13 / 13-15 | 2 / 4 | difficulty 42, base_move 4 | https://lens.sruon.dev/c/9DoEz0lKARPP#packet=5735 |
| 5447 Denizanasi | 5 | 0 | 28 / 28 | small / small | 13 / 13-15 | 0 / 0 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=486426 |
| 5448 Kalamar | 5 | 0 | 40 / 40 | small / small | 10 / 8-10 | 5 / 4, 5 | same | https://lens.sruon.dev/c/haSpxkI52-Be#packet=10286 |
| 5449 Hamsi | 1 | 0 | 21 / 21 | small / small | 11 / 9-11 | 6 / 5, 6 | same | https://lens.sruon.dev/c/haSpxkI52-Be#packet=10061 |
| 5450 Lakerda | 30 | 0 | 16 / 16 | large / large | 6 / 6 | 13 / 13 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=639660 |
| 5451 Kilicbaligi | 1 | 0 | 18 / 18 | large / large | 10 / 6 | 11 / 15 | base_delay 6, base_move 15 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=638999 |
| 5452 Uskumru | 1 | 0 | 24 / 24 | small / small | 4 / 4 | 12 / 12 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=708939 |
| 5453 Istakoz | 2050 | 0 | 35 / 35 | small / small | 4 / 4 | 3 / 3 | same | https://lens.sruon.dev/c/28uNyCCQa0ga#packet=10287 |
| 5454 Mercanbaligi | 1137 | 0 | 31 / 31 | small / small | 7 / 7 | 9 / 9 | same | https://lens.sruon.dev/c/27QlYjHrNFXC#packet=1173394 |
| 5455 Ahtapot | 255 | 0 | 31 / 31 | large / large | 8 / 8 | 7 / 7 | same | https://lens.sruon.dev/c/27QlYjHrNFXC#packet=1174037 |
| 5456 Istiridye | 80 | 0 | 27 / 27 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/7uK0rvjiGKer#packet=31977 |
| 5457 Dil | 2 | 0 | 33 / 33 | small / small | 5 / 5 | 11 / 11 | same | https://lens.sruon.dev/c/7uK0rvjiGKer#packet=35784 |
| 5459 Sazanbaligi | 3 | 0 | 18 / 18 | small / small | 10 / 10 | 14 / 14, 15 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=508387 |
| 5461 Alabaligi | 1 | 0 | 16 / 16 | small / small | 5 / 5 | 11 / 11 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=506539 |
| 5462 Morinabaligi | 1 | 0 | 36 / 36 | small / large | 4 / 4 | 13 / 13 | size_type 1 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=506954 |
| 5463 Yayinbaligi | 1 | 0 | 13 / 13 | large / large | 6 / 6 | 12 / 12 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=666714 |
| 5464 Kaplumbaga | 1 | 0 | 28 / 28 | small / small | 8 / 8 | 5 / 5 | same | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=665721 |
| 5465 Caedarva Frog | 1 | 0 | 17 / 25 | small / small | 6 / 7 | 13 / 5 | difficulty 25, base_delay 7, base_move 5 | https://lens.sruon.dev/c/Hjdwk-1qoNAi#packet=479543 |
| 5466 Trumpet Shell | 11 | 0 | 18 / 18 | small / small | 12 / 12 | 4 / 4 | same | https://lens.sruon.dev/c/zkGw0duja_3C#packet=35630 |
| 5472 Garpike | 1 | 0 | 24 / 24 | small / small | 3 / 3 | 10 / 10 | same | https://lens.sruon.dev/c/zkGw0duja_3C#packet=57762 |
| 5473 Bastore Sweeper | 5 | 0 | 17 / 17 | small / small | 4 / 4 | 2 / 2 | same | https://lens.sruon.dev/c/zkGw0duja_3C#packet=40922 |
| 5475 Gigant Octopus | 1 | 0 -> 1 | 18 / 18 | large / large | 6 / 3 | 9 / 11 | legendary 1, base_delay 3, base_move 11 | https://lens.sruon.dev/c/zkGw0duja_3C#packet=48323 |
| 5817 (not in fishing_fish) | 12 | | | | | | | https://lens.sruon.dev/c/8fzunW_b7wEd#packet=8349 |
| 5949 Mussel | 4 | 0 | 21 / 21 | small / small | 12 / 10, 12 | 2 / 0, 2 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=68080 |
| 5951 Bloodblotch | 2 | 0 | 35 / 35 | large / large | 6 / 4, 6 | 10 / 8, 10 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=69881 |
| 5952 Ruddy Seema | 1 | 0 | 22 / 22 | small / small | 4 / 2, 4 | 6 / 4, 6 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=49049 |
| 5959 Dragonfish | 3 | 0 | 22 / 22 | small / small | 4 / 2, 4 | 9 / 7, 9 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=64185 |
| 5960 Ulbukan Lobster | 3 | 0 | 24 / 24 | small / small | 13 / 11-15 | 6 / 4, 6 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=49282 |
| 5995 Malicious Perch | 16 | 0 | 19 / 19 | large / large | 9 / 7, 9 | 8 / 6, 8 | same | https://lens.sruon.dev/c/ulSL22sfU5HE#packet=54991 |
| 6613 Hoptoad | 14 | 0 | 17 / 17 | small / small | 8 / 8 | 4 / 4 | same | https://lens.sruon.dev/c/Y7yXOAXyXbiM#packet=10782 |
| 9077 Duskcrawler | 4 | 0 | 9 / 9 | small / small | 7 / 7 | 8 / 8 | same | https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=13542 |
| 12522 Rusty Cap | 10 | 0 | 38 / 38 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/KKLiXl3v0f2N#packet=33236 |
| 13454 Copper ring | 1 | 0 | 40 / 40 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/o50gbmyTs8Zm#packet=5391 |
| 14117 Rusty Leggings | 109 | 0 | 26 / 26 | small / small | 13 / 13 | 2 / 2 | same | https://lens.sruon.dev/c/53DI8if-AnhU#packet=10883 |
| 14242 Rusty Subligar | 62 | 0 | 22 / 22 | small / small | 13 / 13 | 2 / 2 | same | https://lens.sruon.dev/c/53DI8if-AnhU#packet=19954 |
| 16606 Rusty Greatsword | 2 | 0 | 57 / 57 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=29115 |
| 16655 Rusty Pick | 1 | 0 | 47 / 47 | small / small | 13 / 13-15 | 2 / 2 | same | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=66815 |

Monsters (fishing_mob): retail values per monster entity, not changed (see the end of this file).

| mob | name | casts | difficulty LSB / retail | delay LSB / retail | move LSB / retail | first cast |
|---|---|---|---|---|---|---|
| 16781313 | Snipper | 1 | 15 / 16 | 11 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/v86RfSRjBmTg#packet=35800 |
| 16781314 | Snipper | 1 | 15 / 15 | 11 / 11 | 15 / 15 | https://lens.sruon.dev/c/v86RfSRjBmTg#packet=36572 |
| 16789505 | Ghost_Crab | 4 | 15 / 16 | 10 / 14 | 15 / 15 | https://lens.sruon.dev/c/_ITMADQhXWTQ#packet=14555 |
| 16789506 | Ghost_Crab | 2 | 15 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/_ITMADQhXWTQ#packet=4125 |
| 16789507 | Greater_Pugil | 1 | 15 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/NZlAAFDTRYzV#packet=703 |
| 16789508 | Kraken | 1 | 15 / 17 | 10 / 7, 9 | 15 / 13-15 | https://lens.sruon.dev/c/_ITMADQhXWTQ#packet=14772 |
| 16789509 | Harajnite | 2 | 15 / 19 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/0MxrCKkld2wb#packet=727 |
| 16789510 | Cyclopean_Conch | 2 | 15 / 38 | 10 / 14 | 15 / 12 | https://lens.sruon.dev/c/RD5rfcrMlz2-#packet=10691 |
| 16793601 | Ghost_Crab | 1 | 15 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/jYsYAcTvifIT#packet=106469 |
| 16793602 | Grindylow | 2 | 16 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/jYsYAcTvifIT#packet=79643 |
| 16793603 | Greater_Pugil | 1 | 17 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/jYsYAcTvifIT#packet=74346 |
| 16793606 | Lancet_Jagil | 2 | 20 / 22 | 10 / 14, 15 | 15 / 12 | https://lens.sruon.dev/c/Vwi1APg4-BdR#packet=3086 |
| 16822273 | Snipper | 1 | 15 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=64246 |
| 16822274 | Blind_Crab | 1 | 15 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/x0juQrk4M20p#packet=3816 |
| 16822276 | Ghost_Crab | 1 | 15 / 17 | 10 / 9 | 15 / 15 | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=60697 |
| 16965638 | Gugru_Orobon | 2 | 15 / 27 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=38823 |
| 16969733 | Blanched_Kraken | 1 | 15 / 19 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=29163 |
| 16969734 | Gugru_Orobon | 1 | 15 / 27 | 10 / 6, 8 | 15 / 13-15 | https://lens.sruon.dev/c/D5Gja4T9LVsP#packet=10381 |
| 16969735 | Southern_Piranu | 1 | 15 / 27 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/2JxWpiRxmIll#packet=43435 |
| 16998401 | Wootzshell | 2 | 16 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/JJ980EyigfBP#packet=16550 |
| 16998403 | Chimera_Clot | 2 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/JJ980EyigfBP#packet=14725 |
| 16998405 | Llamhigyn_Y_Dwr | 1 | 16 / 19 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/JJ980EyigfBP#packet=27334 |
| 17002618 | not in fishing_mob | 1 | | | | https://lens.sruon.dev/c/5SKkVWGtGdog#packet=6103 |
| 17002620 | not in fishing_mob | 1 | | | | https://lens.sruon.dev/c/5SKkVWGtGdog#packet=8239 |
| 17018883 | Thalassic_Pugil | 1 | 15 / 16 | 10 / 10, 12 | 15 / 13-15 | https://lens.sruon.dev/c/haSpxkI52-Be#packet=11944 |
| 17055747 | Anautogenous_Slug | 1 | 16 / 16 | 10 / 10, 12 | 15 / 13-15 | https://lens.sruon.dev/c/l-xtRmcy_9Vx#packet=43572 |
| 17117185 | Submarine Nipper | 3 | 16 / 16 | 14 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/ht34Gep1b7uL#packet=22227 |
| 17117186 | Thalassic Pugil | 1 | 15 / 15 | 11 / 11 | 15 / 15 | https://lens.sruon.dev/c/zkGw0duja_3C#packet=37394 |
| 17186819 | Land_Crab | 1 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/Rn-IJqy5l9Ks#packet=1640 |
| 17203201 | Stag_Crab | 1 | 16 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/6Tvzdhs0XsG-#packet=2714 |
| 17203202 | Spring_Pugil | 1 | 16 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/6Tvzdhs0XsG-#packet=9602 |
| 17203203 | Thread_Leech | 1 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/6Tvzdhs0XsG-#packet=4424 |
| 17203205 | Huge_Leech | 1 | 16 / 19 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/6Tvzdhs0XsG-#packet=18435 |
| 17240065 | Razorjaw_Pugil | 1 | 16 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/ufJxfDze2DP4#packet=3737 |
| 17240069 | Stygian_Pugil | 1 | 16 / 19 | 10 / 8 | 15 / 15 | https://lens.sruon.dev/c/ufJxfDze2DP4#packet=3384 |
| 17252353 | Palm_Crab | 2 | 16 / 16 | 14 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/8DSt05MWqH2U#packet=14458 |
| 17252354 | Savanna_Crab | 1 | 15 / 15 | 11 / 11 | 15 / 15 | https://lens.sruon.dev/c/8DSt05MWqH2U#packet=21647 |
| 17252355 | Mud_Pugil | 1 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=10298 |
| 17261040 | Puffer_Pugil_Brigand | 4 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/GTSML7fs8WnE#packet=2415 |
| 17268738 | Snipper | 1 | 16 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/JG1V7QXj4Gzc#packet=15365 |
| 17268739 | Greater_Pugil | 1 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/JG1V7QXj4Gzc#packet=14831 |
| 17281025 | Ironshell | 1 | 15 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/VidSX3USl2hJ#packet=12077 |
| 17281026 | Ironshell | 1 | 15 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/VidSX3USl2hJ#packet=13196 |
| 17281028 | Bigclaw | 1 | 16 / 17 | 10 / 9 | 15 / 15 | https://lens.sruon.dev/c/VidSX3USl2hJ#packet=16582 |
| 17293313 | Qufim_Pugil | 3 | 16 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=20938 |
| 17293314 | not in fishing_mob | 2 | | | | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=26851 |
| 17293316 | Vepar | 2 | 16 / 17 | 10 / 9 | 15 / 15 | https://lens.sruon.dev/c/Us8zkmec5PI4#packet=23929 |
| 17293318 | Kraken | 2 | 16 / 12 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/f2EaO8GT1izl#packet=13367 |
| 17428482 | Uggalepih_Leech | 1 | 15 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/53DI8if-AnhU#packet=4847 |
| 17428483 | Bloodsucker | 1 | 15 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/53DI8if-AnhU#packet=9893 |
| 17489921 | Scavenger Crab | 1 | 15 / 16 | 11 / 12-15 | 15 / 13-15 | https://lens.sruon.dev/c/xYSMU5ri5R2E#packet=3579 |
| 17489922 | Scavenger Crab | 1 | 15 / 15 | 11 / 9, 11 | 15 / 13-15 | https://lens.sruon.dev/c/xYSMU5ri5R2E#packet=5174 |
| 17498113 | Big_Jaw | 2 | 16 / 16 | 10 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/2fYVqjX6YmWo#packet=2511 |
| 17498114 | Big_Jaw | 2 | 16 / 15 | 10 / 11 | 15 / 15 | https://lens.sruon.dev/c/2fYVqjX6YmWo#packet=13894 |
| 17498115 | not in fishing_mob | 1 | | | | https://lens.sruon.dev/c/2fYVqjX6YmWo#packet=8086 |
| 17498116 | not in fishing_mob | 1 | | | | https://lens.sruon.dev/c/4zACXyjaJ8_y#packet=14387 |
| 17678337 | Sea Pugil | 1 | 16 / 16 | 14 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/oD6ihWi38vEO#packet=12217 |
| 17678338 | Ocean Crab | 1 | 17 / 15 | 9 / 9, 11 | 15 / 13-15 | https://lens.sruon.dev/c/xf7JUDvcdAn-#packet=15854 |
| 17678339 | Ocean Pugil | 1 | 16 / 16 | 10 / 10 | 15 / 15 | https://lens.sruon.dev/c/oD6ihWi38vEO#packet=11545 |
| 17678340 | Pirate Pugil | 2 | 17 / 17 | 9 / 9 | 15 / 15 | https://lens.sruon.dev/c/kIxG6fXbqmkm#packet=30229 |
| 17682433 | Sea Pugil | 1 | 16 / 16 | 14 / 12-15 | 15 / 13-15 | https://lens.sruon.dev/c/yORNJByVy_d-#packet=3861 |
| 17682434 | Ocean Crab | 1 | 17 / 15 | 9 / 9, 11 | 15 / 13-15 | https://lens.sruon.dev/c/v86RfSRjBmTg#packet=64895 |
| 17711106 | not in fishing_mob | 2 | | | | https://lens.sruon.dev/c/oD6ihWi38vEO#packet=18731 |
| 17850374 | Delectable Orobon | 1 | 13 / 13 | 12 / 10, 12 | 15 / 13-15 | https://lens.sruon.dev/c/ghbCzuRGtmAx#packet=1562 |
| 17956865 | not in fishing_mob | 2 | | | | https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=903 |
| 17956866 | not in fishing_mob | 1 | | | | https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=6000 |
| 17956867 | not in fishing_mob | 2 | | | | https://lens.sruon.dev/c/5Mwjcud9Eufx#packet=7238 |
| 17956868 | not in fishing_mob | 1 | | | | https://lens.sruon.dev/c/6vLqb7dY4eZj#packet=3667 |
| 17969153 | Lentic Toad | 1 | 16 / 16 | 14 / 14, 15 | 15 / 15 | https://lens.sruon.dev/c/Y7yXOAXyXbiM#packet=1105 |
| 17969156 | Lentic Toad | 1 | 17 / 17 | 9 / 9 | 15 / 15 | https://lens.sruon.dev/c/Y7yXOAXyXbiM#packet=8207 |

## 3. skill_level against stamina

Every fish whose skill_level fit no retail stamina before, and multi-fish catches.

| fish | casts | skill before / retail | after | first cast |
|---|---|---|---|---|
| 2341 Hydrogauge | 1 | 7 / 20, 21 | 20 | https://lens.sruon.dev/c/VO4l-W1VK5zC#packet=8455 |
| 5329 Tarutaru Snare | 1 | 30 / 0, 1 | 1 | https://lens.sruon.dev/c/9DoEz0lKARPP#packet=5286 |
| 5330 Mithra Snare | 2 | 30 / 0, 1 | 1 | https://lens.sruon.dev/c/9DoEz0lKARPP#packet=5735 |
| 5475 Gigant Octopus | 1 | 80 / 32, 33 | 33 | https://lens.sruon.dev/c/zkGw0duja_3C#packet=48323 |

Multi-fish catches (stamina half by number caught, retail):

| fish | skill | 1 | 2 | 3 | first cast |
|---|---|---|---|---|---|
| 4360 Bastore Sardine | 9 | 22 (240 casts) | 24 (11 casts) | 26 (9 casts) | https://lens.sruon.dev/c/Y-1GH1WUk9gt#packet=2400 |
| 4403 Yellow Globe | 17 | 26 (31 casts) | 28 (6 casts) | 31 (4 casts) | https://lens.sruon.dev/c/Y-1GH1WUk9gt#packet=1167 |
| 4470 Icefish | 49 | 42 (499 casts) | 46 (501 casts) | 50 (532 casts) | https://lens.sruon.dev/c/4KpCvRsZzM0X#packet=100593 |

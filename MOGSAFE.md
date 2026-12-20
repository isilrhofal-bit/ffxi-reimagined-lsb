# Changes made from Mogsafe data

This file lists every change in this repository that was made from
[Mogsafe](https://mogsafe.sruon.dev) capture data, with the ids of the captures used. The
commit of each change also carries a `Mogsafe-Captures: <ids>` trailer, in the last
paragraph of its message with no blank line before Co-Authored-By and Claude-Session.

## Mogsafe's terms

From https://mogsafe.sruon.dev/terms, section "Give back":

> If you use Mogsafe data to change a game server's code or data, you:
>
> - submit that change to [LandSandBoat](https://github.com/LandSandBoat/server) as a pull request, or publish it under an open-source
>   licence, within 30 days of the change going live on any server; and
> - cite the ids of the captures you used, in the pull request or beside what you publish.
>
> This holds for closed and private servers too. You may use Mogsafe data there, but what you
> fix with it goes back to the open projects. LandSandBoat need not accept your change; you
> need only offer it.

This repository publishes such changes under GPL-3.0 (see [FORK.md](FORK.md)).
`tools/lsb-local/lsb-update.sh` warns, before the live server is switched, about each
commit with a `Mogsafe-Captures:` trailer that is not on the fork's `local` branch and was
authored more than 25 days ago.

## Format

One list item per change, newest first:

    - <commit> | <author date, YYYY-MM-DD> | <capture ids, comma-separated> | <what it changed>

`<commit>` is the change's commit hash, abbreviated to 10 characters. The line is added in a
follow-up commit, because a commit cannot contain its own hash.

A change made from more than 20 captures gives a short form in place of the ids. A full list
would make the trailer and this line thousands of characters long.

- In its `Mogsafe-Captures:` trailer: `<N> captures, listed in <path> in this commit`.
- Here: `<N> captures, listed in <path> at <commit>`.

`<path>` is the change's citation file, committed with the change. It has one capture id per
line, each the capture at `https://mogsafe.sruon.dev/c/<id>`. A later refresh of the change
rewrites that file, so a citation names the commit whose copy of the file it means.

`tools/mogsafe/cite.py` writes the citation file, the trailer and this line (see
[tools/mogsafe/README.md](tools/mogsafe/README.md)).

## Changes

- cfb3ff17aa | 2026-12-20 | 3Nx-h-7Gynmb, 5LT_KECyU2I3, Z5JUL053vKHN, l7Ya8QiLAKcU, teqO_B540XR- | 0x00E: an equipped look and a name share a packet only in the long layout (Adventuring Fellow packets)
- f48ce0a30c | 2026-12-19 | 86 captures, listed in tools/mogsafe/changes/mog_garden_whence_1219/citations.list at f48ce0a30c | Mog Garden Whence I came: where retail returns a character
- cc93615465 | 2026-12-17 | 1104 captures, listed in tools/mogsafe/changes/bard_songs_1217/citations.list at cc93615465 | Bard songs: which song replaces or drops another, from retail
- 2b826b3060 | 2026-12-17 | 996 captures, listed in tools/mogsafe/changes/blue_learn_1217/citations.list at 2b826b3060 | Review fixes: mob_skills 1904, 1906 to 1908 and 3952 restored, pet_skills 788 animation 2614 from a player's pet; animations taken only from the kind of user that sends the row; Carol I and II of one element both stay, as retail
- ad7c4584ef | 2026-12-17 | 279 captures, listed in tools/mogsafe/changes/blue_learn_1217/citations.list at ad7c4584ef | Carol II (446 to 453) and Endark II (856) scripts: retail effect and duration
- 3166e1792f | 2026-12-17 | 279 captures, listed in tools/mogsafe/changes/blue_learn_1217/citations.list at 3166e1792f | 52 mob_skills animations set to the one value retail sends; 3968 to 3975 left, retail sends them per user
- 751e190d70 | 2026-12-17 | 279 captures, listed in tools/mogsafe/changes/blue_learn_1217/citations.list at 751e190d70 | Mob skills 2735 to 2742 active with retail animation, area, ready time and added effect, given by new lists 60900 to 60905 only to their retail users, so blue magic 709 and 719 to 728 can be learned
- f2fb12b01a | 2026-12-17 | 1898 captures, listed in tools/mogsafe/changes/door_status_1217/citations.list at f2fb12b01a | Hidden instance doors tied to instances by zone visits: The Ashu Talif _1o3 loaded by The Black Coffin and Against All Odds, Nyzul Isle _250 by Nashmeira's Plea and Waking the Colossus
- de822b3343 | 2026-12-17 | 1888 captures, listed in tools/mogsafe/changes/door_status_1217/citations.list at de822b3343 | Instance doors loaded by the door rule (instance_loader.cpp setLoadedStatus); Arrapago Remnants _22j and The Ashu Talif _1o3 loaded hidden as retail, Nyzul Isle _250 Disappear
- c2a3f830ea | 2026-12-17 | 1469 captures, listed in tools/mogsafe/changes/door_status_1217/citations.list at c2a3f830ea | Dormant Ramparts and Ajido-Marujido in npc_list as retail (instance NPCs load from it); Rampart 3 targetable when it wakes
- 125f51b6e4 | 2026-12-17 | 1469 captures, listed in tools/mogsafe/changes/door_status_1217/citations.list at 125f51b6e4 | Bastok Markets [S] _6lc sent once (17134235 cutscene_only), Bhaflau Thickets _1g2 model out of the world; 18 NPCs given retail's door look, door animations of 21 models set to retail's
- a2ae8d07d3 | 2026-12-17 | 963 captures, listed in tools/mogsafe/changes/blue_spells_1217/citations.list at a2ae8d07d3 | Blue magic review fixes: player bounds for Mortal Ray, Reaving Wind, Bloodrake, Orcish Counterstance, Final Sting; 668 and 741 disabled
- a69656cac3 | 2026-12-17 | 963 captures, listed in tools/mogsafe/changes/blue_spells_1217/citations.list at a69656cac3 | Blue magic leftovers: learn-from reasons corrected, Mighty Guard defense evidence
- c83a693a15 | 2026-12-17 | 961 captures, listed in tools/mogsafe/changes/blue_spells_1217/citations.list at c83a693a15 | Scripts for the 29 active blue magic spells that had none
- 3e8c8e1d34 | 2026-12-17 | 942 captures, listed in tools/mogsafe/changes/blue_spells_1217/citations.list at 3e8c8e1d34 | mob_skills.sql: 180 animations stored as retail sends them, not retail minus 2048
- 0334e6dce1 | 2026-12-17 | 200 captures, listed in tools/mogsafe/changes/blue_spells_1217/citations.list at 0334e6dce1 | blue magic fix round: skillchain enum, Doom duration, drain, Uproot, learn-from TP moves
- 9b9cbf6cdd | 2026-12-17 | 146 captures, listed in tools/mogsafe/changes/blue_spells_1217/citations.list at 9b9cbf6cdd | Blue magic 700 to 751: 35 retail spells enabled with scripts, from the DAT and captures
- a504cad70e | 2026-12-17 | 268 captures, listed in tools/mogsafe/changes/fishing_regen_1217/citations.list at a504cad70e | Fishing regen gains for fish and monsters only, drains notorious monsters; the compiled formula is tested over the retail minigame set
- a3d62743ce | 2026-12-17 | 268 captures, listed in tools/mogsafe/changes/fishing_regen_1217/citations.list at a3d62743ce | Fishing regen from the angler's skill against the catch's, keen sense on Cobalt Jellyfish, Tiger Shark and four fishing monsters; key items as catches for Songbirds in a Snowstorm (its 3 captures also in fishing_keyitems_1217/citations.list)
- 758667efe6 | 2026-12-17 | 35 captures, listed in tools/mogsafe/changes/visual_timing_1217/citations.list at 758667efe6 | Character timers run on each client datagram; fust and tile timing modelled with the tick and the client's datagrams
- 7e9fb174cf | 2026-12-17 | 1009 captures, listed in tools/mogsafe/changes/door_status_1217/citations.list at 7e9fb174cf | Doors loaded with retail's HideFlag kept apart from runtime Disappear; door looks, animation and entity_flags checked against retail
- c361ccd32d | 2026-12-17 | 35 captures, listed in tools/mogsafe/changes/visual_timing_1217/citations.list at c361ccd32d | Retail timing: Ranguemont fust 490 ms after GAMEOK (onGameOk), Shrouded Maw tiles open 3170 ms after their visual, no setPos at Quicksand holes
- 26c75f8d3c | 2026-12-17 | 1009 captures, listed in tools/mogsafe/changes/door_status_1217/citations.list at 26c75f8d3c | Door NPCs with status Disappear spawned and sent with HideFlag (CNpcEntity::isHiddenDoor); Quicksand holes back to no status, Temenos NPC[324] and NPC[326] status normal
- 06df0d0534 | 2026-12-17 | 268 captures, listed in tools/mogsafe/changes/fishing_data_1217/citations.list at 06df0d0534 | Fishing wrong-arrow heal (legendary recovery), multi-fish scaling and 29 fishing_fish rows from every retail cast
- 366d82b42e | 2026-12-17 | 434 captures, listed in tools/mogsafe/changes/action_result_fields_1217/citations.list at 366d82b42e | Action results: defeated bit for spells and job abilities, BLU AoE hit distortion and knockback, Corsair bust die face
- 708e1247b6 | 2026-12-17 | 3542 captures, listed in tools/mogsafe/changes/info_bit4_1217/citations.list at 708e1247b6 | result.info value 4 on every Spirit Jump, Soul Jump and Last Stand result, hit or miss
- d0ef02458c | 2026-12-17 | 77 captures, listed in tools/mogsafe/changes/door_visuals_1217/citations.list at d0ef02458c | Quicksand Caves sand holes _5sl to _5sp spawned (status normal); Ranguemont Pass fust sent to characters in range (entityVisualPacketInRange); recipients of Pso'Xja, Shrouded Maw and Full Moon Fountain zone-in visuals checked
- c12bfbedf2 | 2026-12-17 | 76 captures, listed in tools/mogsafe/changes/door_visuals_1217/citations.list at c12bfbedf2 | Cermet Portal (_iy9) crki/cryq on talk; Quicksand Caves sand holes sc02-sc05 and opening; _5sp starts closed
- 179cadd518 | 2026-12-17 | 0uRPBDBQLBQC, 133dpEGMCUg7, 45ILhBEnStk1, AiCXOvPYeWem, DMvm06Zg4027, J6YKsmPKPdV-, KDRkBynUt6A_, NqDCaTgGx_da, V93n6d-eg_FC, bh6Xe6G56amd, cALrWqO4ETyY, k-AIj_7DrlP1, kb4Yckiw69Mj, mcFV8UvFevEz, nbRqdtxrnCqa, uYHq5l2RI2K8, xzqq22vkqEgI | Ranguemont Pass: fust on the character at every zone-in
- e294928d1f | 2026-12-17 | 118 captures, listed in tools/mogsafe/changes/event_visuals_1217/citations.list at e294928d1f | entity visuals (0x039) after event ends: The Garden of Ru'Hmet event 156, Arrapago Reef events 13 and 15, Ranguemont Pass Myffore's event 1 (Stone Plat)
- ca64d5b302 | 2026-12-17 | 820 captures, listed in tools/mogsafe/changes/zone_visuals_all_1217/citations.list at ca64d5b302 | zone-in visuals (0x039) of The Garden of Ru'Hmet (lop2, lop3, slp2, slp3 removed), Grand Palace of Hu'Xzoi and Caedarva Mire (retail order), Nyzul Isle (none) and Aht Urhgan Whitegate (none in the Mog House)
- d034444486 | 2026-12-17 | 88 captures, listed in tools/mogsafe/changes/zone_visuals_1217/citations.list at d034444486 | zone-in visuals (0x039) on the character in Pso'Xja, The Shrouded Maw and Full Moon Fountain; 15 Pso'Xja visuals retail does not send removed
- 056b5830a7 | 2026-12-17 | 2uqGQzDrFFuR, 5Mwjcud9Eufx, 5SKkVWGtGdog, 6vLqb7dY4eZj, 9DVR_pHBWBGL, BL2awP8BSNmR, FhjghXg75qEJ, G-XSsTLGYJUV, Hjdwk-1qoNAi, Q_ICegBn7nOq, Y7yXOAXyXbiM, ht34Gep1b7uL, zkGw0duja_3C | fishing areas, catches and fishing monsters for Vunkerl Inlet [S], Everbloom Hollow, Escha - Zi'Tah and Reisenjima
- 4181fb453e | 2026-12-16 | 247 captures, listed in tools/mogsafe/changes/fishing_server_1216/citations.list at 4181fb453e | fishing server: arrow damage, stamina 95 to 105, too-soon refusal, area radius, Arrowwood Log delay and move, message offsets of 72 zones
- 4616421ce9 | 2026-12-16 | ghbCzuRGtmAx, ulSL22sfU5HE, vtXgXfJqKEvN | Foret de Hennetiel fishing: skill and level from the exact stamina divisor, shellfish flags on Mussel and Ulbukan Lobster
- 87e6b37dc3 | 2026-12-16 | ghbCzuRGtmAx, ulSL22sfU5HE, vtXgXfJqKEvN | Foret de Hennetiel fishing areas, catches, bait affinities and fishing monsters
- a1641b1db5 | 2026-12-16 | Zzc3jMqCLiBh, L4N8tcvHTN-e | Mog Garden tests: Mog Dinghy 1015 option 2 and 1089 option 3 landing positions (tests only; scripts already matched)
- 56057e630c | 2026-12-16 | WA0jIsIB7V3H, szpNtVsMOnhY | Mog Dinghy: event 1015 option 3 lands in Eastern Adoulin at the captured 0x00A position
- 38aec0b416 | 2026-12-15 | WA0jIsIB7V3H, szpNtVsMOnhY | Mog Dinghy: event 1015 option 3 goes to Eastern Adoulin (comment only; the landing position is not read yet)
- 67c7f790eb | 2026-12-15 | 68 captures, listed in tools/mogsafe/changes/mog_garden/citations.list at 67c7f790eb | Mog Garden gathering item lists, crops per seed and harvest charges per rank
- 5cbffe9b45 | 2026-12-10 | 9zdRIV4-IXt5, GnS39GKGND-I, blzrE1h1P9bl, d33djWYKOfz0, fx3vfRimjHhf, g1uTmDiXXKYu | Reive kills give no points, gil or items (no_kill_reward, no_drops)
- 710edde347 | 2026-12-10 | 9zdRIV4-IXt5, GnS39GKGND-I, blzrE1h1P9bl, d33djWYKOfz0, fx3vfRimjHhf, g1uTmDiXXKYu | Reive monsters and obstacles give no experience points and drop nothing
- b32a9a1c88 | 2026-12-10 | C9nkc1fbPVbY, aYzEw0ami-nU, VCNcyzvK46hF, sgInqZ8jEeKF, UWeEU5JXOhBv | Colonization Reives: every participant paid at the end; stray countdown stand-in of 5 s (scripts/globals/colonization_reives.lua)
- 1ac0beca2b | 2026-12-10 | 160 captures, listed in tools/mogsafe/changes/entity_ids/citations.list at 1ac0beca2b | Entity ids of 40 zones renumbered to the 2026-12 client (positions of unnamed NPCs)
- a1fbf534d4 | 2026-12-10 | EVvlsvGea1KV, GnS39GKGND-I | Colonization Reive end rewards: the item list for Yahse Hunting Grounds (scripts/globals/colonization_reive_data.lua)
- d75cd2e3a7 | 2026-12-08 | 4592 captures, listed in tools/mogsafe/changes/mob_data/tp_moves/citations.list at d75cd2e3a7 | Mob TP move lists from retail
- 24053f784a | 2026-12-08 | 4526 captures, listed in tools/mogsafe/changes/mob_data/spells/citations.list at 24053f784a | Mob spell lists from retail
- 65ab71104d | 2026-12-08 | 1013 captures, listed in tools/mogsafe/changes/mob_data/immunity/citations.list at 65ab71104d | Mob immunities from retail
- a8f0746d93 | 2026-12-08 | 859 captures, listed in tools/mogsafe/changes/mob_data/respawn/citations.list at a8f0746d93 | Mob respawn times from retail
- c09326a8f3 | 2026-12-08 | 592 captures, listed in tools/mogsafe/changes/mob_data/job/citations.list at c09326a8f3 | Mob job traits from retail
- 62dc371e75 | 2026-12-08 | 543 captures, listed in tools/mogsafe/changes/mob_data/delay/citations.list at 62dc371e75 | Mob attack delay from retail
- 1e599af1ba | 2026-12-08 | 1234 captures, listed in tools/mogsafe/changes/mob_data/hp/citations.list at 1e599af1ba | Mob max HP from retail
- cd02f862aa | 2026-12-08 | 3484 captures, listed in tools/mogsafe/changes/mob_data/level/citations.list at cd02f862aa | Mob level ranges from retail
- 3279dff4ad | 2026-12-08 | 790 captures, listed in tools/mogsafe/changes/shops/citations.list at 3279dff4ad | Shop fixes: Solby-Maholby Norg fame and bases, Gekko and Barone Manopolas enum ids, Green Thumb Moogle campaign items removed
- 4e826093c4 | 2026-12-08 | 790 captures, listed in tools/mogsafe/changes/shops/citations.list at 4e826093c4 | Shops for Bernegeois and Malgrom (Eastern Adoulin)
- f01462c499 | 2026-12-08 | 790 captures, listed in tools/mogsafe/changes/shops/citations.list at f01462c499 | NPC shop base prices and stock (Valeriano, Tenshodo, nation shops, Chomo Jinjahl, Green Thumb Moogle, Curio Vendor Moogle, Shinogi in three guilds)
- 5b8afb17cd | 2026-12-08 | 776 captures, listed in tools/mogsafe/changes/shops/citations.list at 5b8afb17cd | Fame price ranks for Amalasanda, Akamafula (Norg), Falgima, Generoit (Selbina/Rabao), Capucine (San d'Oria), Tahn Posbei (Windurst)
- 60a53a5218 | 2026-12-08 | 6582 captures, listed in tools/weather/citations.list at 60a53a5218 | zone weather: retail weathers added per zone (sql/zone_weather.sql) and fog rule per zone (sql/zone_weather_fog.sql), by tools/weather

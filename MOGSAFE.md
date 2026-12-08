# Changes made from Mogsafe data

This file lists every change in this repository that was made from
[Mogsafe](https://mogsafe.sruon.dev) capture data, with the ids of the captures used. The
commit of each change also carries a `Mogsafe-Captures: <ids>` trailer.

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

- 3279dff4ad | 2026-12-08 | 790 captures, listed in tools/mogsafe/changes/shops/citations.list at 3279dff4ad | Shop fixes: Solby-Maholby Norg fame and bases, Gekko and Barone Manopolas enum ids, Green Thumb Moogle campaign items removed
- 4e826093c4 | 2026-12-08 | 790 captures, listed in tools/mogsafe/changes/shops/citations.list at 4e826093c4 | Shops for Bernegeois and Malgrom (Eastern Adoulin)
- f01462c499 | 2026-12-08 | 790 captures, listed in tools/mogsafe/changes/shops/citations.list at f01462c499 | NPC shop base prices and stock (Valeriano, Tenshodo, nation shops, Chomo Jinjahl, Green Thumb Moogle, Curio Vendor Moogle, Shinogi in three guilds)
- 5b8afb17cd | 2026-12-08 | 776 captures, listed in tools/mogsafe/changes/shops/citations.list at 5b8afb17cd | Fame price ranks for Amalasanda, Akamafula (Norg), Falgima, Generoit (Selbina/Rabao), Capucine (San d'Oria), Tahn Posbei (Windurst)
- 60a53a5218 | 2026-12-08 | 6582 captures, listed in tools/weather/citations.list at 60a53a5218 | zone weather: retail weathers added per zone (sql/zone_weather.sql) and fog rule per zone (sql/zone_weather_fog.sql), by tools/weather

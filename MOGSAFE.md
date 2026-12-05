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

One line per change, newest first:

    <commit> | <author date, YYYY-MM-DD> | <capture ids, comma-separated> | <what it changed>

## Changes

None yet. No change in this repository has used Mogsafe data.

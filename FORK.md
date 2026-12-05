# FFXI Reimagined: LandSandBoat server fork

This repository is the server part of the FFXI Reimagined project. Its public repositories
are named `ffxi-reimagined-*`; this one is https://github.com/isilrhofal-bit/ffxi-reimagined-lsb.

It holds the changes our private server runs, on top of
[LandSandBoat](https://github.com/LandSandBoat/server). The changes are on branch `local`.

## Licence

GPL-3.0, the same as LandSandBoat. See [LICENSE](LICENSE).

## Not offered upstream

Part of this work was written with AI tools, and its commits carry `Co-Authored-By` trailers
for them. LandSandBoat's rules for contributions do not allow those trailers (see
[AGENTS.md](AGENTS.md) and [docs/ai_agents/README.md](docs/ai_agents/README.md)), so these
changes are published here and not sent to LandSandBoat as pull requests.

## Changes made from Mogsafe data

A change made from [Mogsafe](https://mogsafe.sruon.dev) capture data has this trailer in its
commit message, with the ids of the captures it used:

    Mogsafe-Captures: <id>, <id>

Each such change is also listed in [MOGSAFE.md](MOGSAFE.md), as Mogsafe's terms
(https://mogsafe.sruon.dev/terms) require.

## Updates from LandSandBoat

`tools/lsb-local/lsb-update.sh` merges LandSandBoat's `base` into `local`. It does not
rebase, so the commit ids of our changes do not change after they are published.

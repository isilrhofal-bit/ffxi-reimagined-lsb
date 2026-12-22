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

It goes in the message's last paragraph, with the Co-Authored-By and Claude-Session lines and
no blank line between them; git reads only the last paragraph as trailers.
`python3 -I tools/mogsafe/cite.py trailer <change dir> --message <draft>` puts it there.

For more than 20 captures the trailer names the committed citation file instead, in the
short form [MOGSAFE.md](MOGSAFE.md) describes.

Each such change is also listed in [MOGSAFE.md](MOGSAFE.md), as Mogsafe's terms
(https://mogsafe.sruon.dev/terms) require.

## Reserved ids

Rows this fork adds to tables that LandSandBoat numbers itself use id blocks that
LandSandBoat does not use, so its next ids never collide with ours:

| Table | Fork block | LandSandBoat uses | Written by |
|---|---|---|---|
| `mob_spell_lists` (`spell_list_id`) | 4000 to 4999 | up to 568; the server reads ids below 5000 (`MAX_MOBSPELLLIST_ID`) | `tools/mogsafe/changes/mob_data/spells/gen.py` |
| `mob_skill_lists` (`skill_list_id`) | 60000 to 60999 | up to 2114, and the Ambuscade block from 30000 | `tools/mogsafe/changes/mob_data/tp_moves/gen.py` |
| `data/enums/mob_mod.yaml` (mob mod ids) | 1000 to 1099 | up to 100 | by hand (`no_kill_reward` 1000) |
| `fishing_group` (`groupid`) | 4000 to 4999 | up to 140 | by hand (Foret de Hennetiel 4000 to 4002, checked by `tools/mogsafe/changes/fishing_hennetiel/test_fishing_hennetiel.py`; Vunkerl Inlet [S], Everbloom Hollow, Escha - Zi'Tah and Reisenjima 4003 to 4011, checked by `tools/mogsafe/changes/fishing_zones_1216/test_fishing_zones.py`) |

Each generator writes its lists between a header and an end comment at the end of the
table, and rewrites only that region. It takes the next ids of its block that the file
does not already use outside that region.

## Updates from LandSandBoat

`tools/lsb-local/lsb-update.sh` merges LandSandBoat's `base` into `local`, or into a branch
made from `local`. It does not rebase, so the commit ids of our changes do not change after
they are published.

`tools/lsb-local/build-image.sh` is its image build (step 3) on its own. Build images in the
builder container `lsb-local-builder` only through these two scripts: builds there share
BuildKit's `/xiadmin/build` cache, and two at once break each other ("internal compiler
error: Bus error"). The scripts take turns through a lock (`tools/lsb-local/lock.sh`) and
print which build they wait for; `tools/lsb-local/test-build-lock.sh` tests that.

`docker/ubuntu.Dockerfile` and `docker/alpine.Dockerfile` differ from LandSandBoat's in one
place: their `/xiadmin/build` cache mount has `sharing=locked`, so a build started some
other way also waits for that cache instead of rebuilding it under a running build.

A test project kept with `lsb-update.sh --keep-test` stays up after the script and its lock
have ended. A marker (`test-project.kept` in the lock directory) names the run that kept it,
and later runs refuse to start while the project exists, printing the command that removes
it; `--replace-test` removes it instead.

## Branches and the live server

- `local`: our changes on top of LandSandBoat. The live server's checkout runs this branch.
  When the server is switched to a new image, `local` is fast-forwarded to the commit the
  image was built from (`git merge --ff-only`); it is never reset or rebased.
- `base`: a copy of LandSandBoat's `base` (`origin/base`). Our changes do not go on it.

Nothing is pushed to LandSandBoat from the live checkout. In that checkout,
`remote.origin.pushurl` is set to a value that cannot be pushed to, and branch `base` has no
upstream. The update script never pushes; `local` is pushed to the fork by hand.

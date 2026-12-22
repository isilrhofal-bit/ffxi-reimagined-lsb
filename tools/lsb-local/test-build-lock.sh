#!/usr/bin/env bash
# Tests that image builds and test-project runs of tools/lsb-local take turns (lock.sh).
#
# Runs the real lsb-update.sh twice at once, from two worktrees of a throwaway repository,
# with docker, systemd-run and systemctl replaced by stubs that record what they were asked
# to do and when. No Docker and no live service is touched; it takes about 15 s.
#
#   1. two lsb-update.sh runs: their image builds do not overlap, their test-project
#      commands do not interleave, and the second run prints which run it waits for
#   2. build-image.sh waits while an lsb-image-build-* unit of a stopped script is active,
#      and names that unit
#
# Usage: tools/lsb-local/test-build-lock.sh
#   LSB_TEST_SCRIPTS: a directory with other copies of the scripts to test (default: this one)

set -euo pipefail

SRC=${LSB_TEST_SCRIPTS:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
T=$(mktemp -d "${XDG_CACHE_HOME:-$HOME/.cache}/lsb-local-test.XXXXXX")
[ -n "${LSB_TEST_KEEP:-}" ] || trap 'rm -rf -- "$T"' EXIT
FAILS=0
ok() { echo "ok   $*"; }
fail() { echo "FAIL $*"; FAILS=$((FAILS + 1)); }

mkdir -p "$T/bin" "$T/state/units" "$T/state/images" "$T/home/.config/secrets"
: > "$T/state/events"
echo "LSB_DB_PASSWORD=stub" > "$T/home/.config/secrets/environment.env"

# --- stubs ---------------------------------------------------------------------------
cat > "$T/bin/docker" <<'EOF'
#!/usr/bin/env bash
S=$LSB_STUB_STATE
ev() { echo "$(date +%s.%N) $LSB_TEST_RUN $*" >> "$S/events"; }
tagfile() { printf '%s/images/%s' "$S" "$(printf %s "$1" | tr -c 'A-Za-z0-9._-' _)"; }
case "$1" in
    buildx)
        case "$2" in
            build)
                shift 2
                tag="" rev="" builder=""
                while [ $# -gt 0 ]; do
                    case "$1" in
                        -t) tag=$2; shift ;;
                        --label) rev=${2#*=}; shift ;;
                        --builder) builder=$2; shift ;;
                    esac
                    shift
                done
                if [ "$builder" = lsb-local-builder ]; then
                    ev build-start "$tag"
                    sleep 2
                    ev build-end "$tag"
                fi
                echo "$rev" > "$(tagfile "$tag")" ;;
        esac ;;
    rmi) rm -f "$(tagfile "$2")" ;;
    image) # image inspect [--format F] IMAGE
        f=$(tagfile "${!#}")
        [ -f "$f" ] || exit 1
        [ "$3" != --format ] || cat "$f" ;;
    ps) case "$*" in *service=database*) echo livedb ;; esac ;;
    exec)
        case "$*" in
            *livedb*) echo "-- Dump completed" ;;
            *--no-data*) ev "test-db schema"; printf 'CREATE TABLE `chars` (\n) ENGINE=InnoDB;\n' ;;
            *" -e "*SELECT*) echo 5 ;;
            *" -e "*) ev "test-db update" ;;
            *) ev "test-db load"; cat > /dev/null ;;
        esac ;;
    run) case "$*" in *python*) echo chars ;; esac ;;
    compose) # compose -f FILE ARGS
        shift 3
        ev "compose $*"
        case "$*" in
            "ps -q database") echo testdb ;;
            "ps -q map") echo testmap ;;
            "logs map") echo "The map-server is ready" ;;
            "up -d --wait database") sleep 3 ;;
        esac ;;
esac
exit 0
EOF
cat > "$T/bin/systemd-run" <<'EOF'
#!/usr/bin/env bash
unit="" dir=.
while [ "$1" != -- ]; do
    case "$1" in
        --unit=*) unit=${1#--unit=} ;;
        --working-directory=*) dir=${1#*=} ;;
    esac
    shift
done
shift
touch "$LSB_STUB_STATE/units/$unit"
rc=0
(cd "$dir" && "$@") || rc=$?
rm -f "$LSB_STUB_STATE/units/$unit"
exit $rc
EOF
cat > "$T/bin/systemctl" <<'EOF'
#!/usr/bin/env bash
ls "$LSB_STUB_STATE/units" | grep '^lsb-image-build-' | sed 's/$/ loaded active running stub/'
exit 0
EOF
chmod +x "$T/bin/"*

# --- repository: live checkout on local, worktrees a and b on branches made from it -----
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1
export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.invalid
export GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.invalid
L=$T/live
git init -q -b local "$L"
mkdir -p "$L/tools/lsb-local" "$L/docker"
cp "$SRC"/*.sh "$SRC"/*.yml "$SRC"/*.Dockerfile "$L/tools/lsb-local/"
echo "services: {}" > "$L/docker-compose.yml"
printf "name: lsb-live\n" > "$L/docker-compose.local.yml"
echo "FROM scratch" > "$L/docker/ubuntu.Dockerfile"
# Step 1 of lsb-update.sh reads these two values.
mkdir -p "$L/src/login" "$L/settings/default"
echo "SupportedXiloaderVersion = 1" > "$L/src/login/auth_session.h"
echo "CLIENT_VER = 1" > "$L/settings/default/login.lua"
git -C "$L" add -A
git -C "$L" commit -q -m base
git -C "$L" update-ref refs/remotes/origin/base HEAD
for r in a b; do
    git -C "$L" worktree add -q -b "$r" "$T/$r" local
    git -C "$T/$r" commit -q --allow-empty -m "$r"
done
SHA_A=$(git -C "$T/a" rev-parse --short=10 HEAD)
SHA_B=$(git -C "$T/b" rev-parse --short=10 HEAD)

in_env() { # run name, command...
    local run=$1
    shift
    env -u KULUU_BIN HOME="$T/home" PATH="$T/bin:$PATH" LSB_TEST_RUN="$run" \
        LSB_STUB_STATE="$T/state" LSB_WORK_DIR="$T/work-$run" LSB_BACKUP_DIR="$T/backup-$run" \
        LSB_LIVE_DIR="$L" LSB_LOCK_DIR="$T/locks" LSB_LOCK_POLL=1 "$@"
}
update() { # worktree
    local rc=0
    (cd "$T/$1" && in_env "$1" tools/lsb-local/lsb-update.sh --no-fetch --no-merge) \
        > "$T/out-$1" 2>&1 || rc=$?
    echo "$rc" > "$T/rc-$1"
}

# --- 1. two lsb-update.sh runs at once ----------------------------------------------
echo "1. two lsb-update.sh runs at once (lsb-local:$SHA_A from a, lsb-local:$SHA_B from b)"
update a &
sleep 0.5
update b &
wait
for r in a b; do
    if [ "$(cat "$T/rc-$r")" = 0 ]; then ok "run $r exits 0"
    else fail "run $r exits $(cat "$T/rc-$r"); its last lines:"; tail -n 5 "$T/out-$r" | sed 's/^/       /'; fi
done
sort -n "$T/state/events" > "$T/events"
# Builds in time order must be start, end, start, end, each end of the build before it.
BUILDS=$(awk '$3 ~ /^build-/ { printf "%s:%s ", $3, $4 }' "$T/events")
if printf '%s\n' "$BUILDS" | grep -qE '^build-start:([^ ]+) build-end:\1 build-start:([^ ]+) build-end:\2 $'; then
    ok "the two image builds took turns: $BUILDS"
else
    fail "the image builds overlapped or are missing: $BUILDS"
fi
ORDER=$(awk '$3 == "compose" || $3 == "test-db" { printf "%s", $2 }' "$T/events" | tr -s ab)
if [ "$ORDER" = ab ] || [ "$ORDER" = ba ]; then
    ok "the test-project commands of the two runs did not interleave"
else
    fail "the test-project commands interleaved (runs in order: $(awk '$3 == "compose" || $3 == "test-db" { printf "%s", $2 }' "$T/events"))"
fi
if grep -q "waiting for the image-build lock .*held by: lsb-local:$SHA_A from $T/a branch a" "$T/out-b"; then
    ok "run b printed that it waits for the build of lsb-local:$SHA_A"
else
    fail "run b did not print which build it waits for"
fi
if grep -q "waiting for the test-project lock .*held by: test project lsb-test for lsb-local:$SHA_A" "$T/out-b"; then
    ok "run b printed that it waits for run a's test project"
else
    fail "run b did not print which test project it waits for"
fi

# --- 2. a build unit left running by a stopped script ---------------------------------
echo "2. build-image.sh while lsb-image-build-0000000000 is active"
: > "$T/state/events"
touch "$T/state/units/lsb-image-build-0000000000"
( sleep 2; echo "$(date +%s.%N) x unit-gone" >> "$T/state/events"; rm -f "$T/state/units/lsb-image-build-0000000000" ) &
rc=0
in_env c "$L/tools/lsb-local/build-image.sh" "$T/a" a > "$T/out-c" 2>&1 || rc=$?
wait
sort -n "$T/state/events" > "$T/events"
if [ "$rc" = 0 ] && [ "$(awk '{ printf "%s ", $3 }' "$T/events")" = "unit-gone build-start build-end " ]; then
    ok "the build started after the unit ended"
else
    fail "exit $rc, events: $(awk '{ printf "%s ", $3 }' "$T/events")"
fi
if grep -q "waiting for the build unit(s) lsb-image-build-0000000000" "$T/out-c"; then
    ok "build-image.sh named the unit it waits for"
else
    fail "build-image.sh did not name the unit it waits for"
fi

echo
if [ "$FAILS" = 0 ]; then echo "all passed"; else echo "$FAILS failed"; exit 1; fi

#!/usr/bin/env bash
# Bring this fork up to upstream LandSandBoat and prepare a local server image, without
# touching the live services:
#
#   1. fetch origin and report what upstream changed since our base
#   2. merge origin/base into the current branch, in this worktree: `local`, or a branch made
#      from it while the live checkout has `local` checked out (git lets only one worktree
#      hold a branch). Our commits keep their ids, so the image label below always names a
#      commit that exists. Then list the Mogsafe-Captures: commits not yet on fork/local
#      (as in step 7)
#   3. build docker/ubuntu.Dockerfile as lsb-local:<short hash> (build-image.sh; builds take
#      turns, see lock.sh)
#   4. mysqldump the live database to a dated file
#   5. load that dump into a separate test project (tools/lsb-local/docker-compose.test.yml;
#      one run at a time, see lock.sh),
#      run dbtool's update and migrations on the copy, and report what changed
#   6. start the test server; with KULUU_BIN set, log the test character in through it
#   7. list the commits with a Mogsafe-Captures: trailer that are not on fork/local yet, in
#      the image, HEAD, the live checkout and the running map container's image, and warn
#      for each authored more than 25 days ago (Mogsafe's terms: publish within 30 days of
#      running on a server); the script never pushes
#   8. remove the test project and print the commands that switch the live server: the live
#      checkout runs branch `local` and is fast-forwarded to the image's commit
#
# Usage: tools/lsb-local/lsb-update.sh [--no-fetch] [--no-merge] [--any-branch] [--image TAG]
#            [--keep-test] [--replace-test] [--accept-data-changes]
#        tools/lsb-local/lsb-update.sh --backup-only
#        tools/lsb-local/lsb-update.sh --record-state
#
#   --no-fetch     use origin/base and fork/local as they are (fetch neither)
#   --no-merge     build the current HEAD as it is (--no-rebase is the old name, still accepted)
#   --any-branch   build a branch that does not contain `local` (step 2 refuses otherwise)
#   --image TAG    skip the build and test an existing image
#   --keep-test    leave the test project running (remove it later with the printed command).
#                  Later runs refuse to start while it exists (a marker in LSB_LOCK_DIR names
#                  the run that kept it)
#   --replace-test remove a test project that is still there (kept with --keep-test, left by
#                  a stopped run, or started by another script) instead of refusing
#   --accept-data-changes  go on to step 6 although the copy lost player rows or tables
#   --backup-only  only write a dump of the live database (step 4) and print its path
#   --record-state only write what the rollback goes back to (the live checkout's branch and
#                  HEAD, the map container's image, tag and compose files) to a state file
#                  and print its full path; fails when a value cannot be read. The Mogsafe
#                  list of step 7 (live HEAD and running image) goes to stderr
#
# Environment (all optional):
#   LSB_LIVE_DIR      live server directory (default: the main worktree of this repository)
#   LSB_BACKUP_DIR    where dumps go (default: ~/Code/ffxi-reimagined/backups/lsb-db)
#   LSB_WORK_DIR      build context and logs (default: ~/Code/ffxi-reimagined/scratch/lsb-update)
#   LSB_LIVE_PROJECT  Docker Compose project of the live server (default: `name:` in the live
#                     docker-compose.local.yml, else the live directory's name)
#   LSB_BUILD_MEMORY  memory limit of the build container (default: 10g)
#   LSB_BUILD_CPUS    CPUs of the build container, as a cpuset (default: 0-3; also sets -j)
#   LSB_LOCK_DIR      where the lock files are (lock.sh)
#   KULUU_BIN         a kuluu binary; when set, step 6 logs the test character in
#   KULUU_ACCOUNT     prefix of the secrets keys of that character (default LSB_TEST:
#                     LSB_TEST_USER/_PASS/_CHAR; LSB_TEST2 for the second test character)
#   KULUU_TIMEOUT     seconds to wait for that login (default: 120)
#
# Secrets: LSB_DB_PASSWORD (and LSB_TEST_USER/PASS/CHAR for the login) are read from
# ~/.config/secrets/environment.env one key at a time. They reach programs only through
# the environment, never through argv, and are never printed.

set -euo pipefail

die() { echo "lsb-update: $*" >&2; exit 1; }
step() { printf '\n== %s\n' "$*"; }

NO_FETCH=0 NO_MERGE=0 ANY_BRANCH=0 KEEP_TEST=0 REPLACE_TEST=0 BACKUP_ONLY=0 RECORD_STATE=0 ACCEPT_DATA=0 IMAGE=""
while [ $# -gt 0 ]; do
    case "$1" in
        --no-fetch) NO_FETCH=1 ;;
        --no-merge|--no-rebase) NO_MERGE=1 ;;
        --any-branch) ANY_BRANCH=1 ;;
        --keep-test) KEEP_TEST=1 ;;
        --replace-test) REPLACE_TEST=1 ;;
        --accept-data-changes) ACCEPT_DATA=1 ;;
        --backup-only) BACKUP_ONLY=1 ;;
        --record-state) RECORD_STATE=1 ;;
        --image) shift; IMAGE="${1:?--image needs a tag}" ;;
        -h|--help) sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown argument: $1" ;;
    esac
    shift
done

REPO=$(git rev-parse --show-toplevel)
HERE="$REPO/tools/lsb-local"
# shellcheck source=tools/lsb-local/lock.sh
. "$HERE/lock.sh"
LIVE_DIR=${LSB_LIVE_DIR:-$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")}
# The compose project name is pinned in docker-compose.local.yml (`name:`), so the containers and the
# database volume keep their names when the checkout moves; the folder name is only the fallback.
LIVE_PROJECT=${LSB_LIVE_PROJECT:-}
if [ -z "$LIVE_PROJECT" ] && [ -f "$LIVE_DIR/docker-compose.local.yml" ]; then
    LIVE_PROJECT=$(sed -n 's/^name:[[:space:]]*//p; T; q' "$LIVE_DIR/docker-compose.local.yml")
fi
LIVE_PROJECT=${LIVE_PROJECT:-$(basename "$LIVE_DIR")}
BACKUP_DIR=${LSB_BACKUP_DIR:-$HOME/Code/ffxi-reimagined/backups/lsb-db}
WORK=${LSB_WORK_DIR:-$HOME/Code/ffxi-reimagined/scratch/lsb-update}
BUILD_MEMORY=${LSB_BUILD_MEMORY:-10g}
BUILD_CPUS=${LSB_BUILD_CPUS:-0-3}
SECRETS=$HOME/.config/secrets/environment.env
TEST_COMPOSE="$HERE/docker-compose.test.yml"
TEST_PROJECT=lsb-test # must match `name:` in docker-compose.test.yml
TEST_MAP_PORT=64230
MIN_FREE_GB=20
STAMP=$(date +%Y-%m-%d-%H%M%S)

secret() { grep "^$1=" "$SECRETS" | cut -d= -f2-; }

export LSB_DB_PASSWORD
LSB_DB_PASSWORD=$(secret LSB_DB_PASSWORD)
[ -n "$LSB_DB_PASSWORD" ] || die "LSB_DB_PASSWORD is not in $SECRETS"
export MYSQL_PWD="$LSB_DB_PASSWORD" # read by mariadb clients; passed as `docker exec -e MYSQL_PWD`

[ -f "$LIVE_DIR/docker-compose.yml" ] || die "no docker-compose.yml in $LIVE_DIR (set LSB_LIVE_DIR)"
mkdir -p "$WORK" "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
# Full paths: the dump and state file paths are printed for use from another shell.
BACKUP_DIR=$(realpath "$BACKUP_DIR")

live_db() {
    docker ps -q --filter "label=com.docker.compose.project=$LIVE_PROJECT" \
        --filter label=com.docker.compose.service=database
}

backup_live() {
    local cid out
    cid=$(live_db)
    [ -n "$cid" ] || die "the live database container ($LIVE_PROJECT) is not running"
    out="$BACKUP_DIR/xidb-$STAMP-${1:-backup}.sql.gz"
    # --single-transaction is consistent for the InnoDB tables only; LSB also has Aria and
    # MyISAM tables. Stop connect/search/world/map first for a dump that has to be exact
    # (the switch steps do).
    docker exec -e MYSQL_PWD "$cid" mariadb-dump -uxiadmin --single-transaction --routines \
        --triggers --events --hex-blob --databases xidb | gzip -6 > "$out.part"
    zcat "$out.part" | tail -n 1 | grep -q '^-- Dump completed' || die "dump $out.part is incomplete"
    chmod 600 "$out.part"
    mv "$out.part" "$out"
    BACKUP="$out"
    echo "backup: $BACKUP ($(du -h "$BACKUP" | cut -f1) gzip, $(zcat "$BACKUP" | wc -c) bytes SQL)"
}

live_map() {
    docker ps -q --filter "label=com.docker.compose.project=$LIVE_PROJECT" \
        --filter label=com.docker.compose.service=map
}

map_revision() { # container: the commit its image was built from (its label), or nothing
    [ -n "$1" ] || return 0
    docker inspect --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}' "$1" \
        2> /dev/null || true
}

# Changes made from Mogsafe data carry a "Mogsafe-Captures: <ids>" trailer; Mogsafe's terms
# require them published within 30 days of running on any server. These only read and warn:
# they fetch fork/local when they can and never push.
MOGSAFE_WARN_DAYS=25
FORK_STATE="" # checked: fork/local fetched or found as it is; missing: the fork has no local
fork_fetch() { # once per run
    [ -z "$FORK_STATE" ] || return 0
    FORK_STATE=checked
    if [ "$NO_FETCH" = 1 ]; then
        echo "fork/local not fetched (--no-fetch)"
        return 0
    fi
    git -C "$REPO" remote get-url fork > /dev/null 2>&1 || { echo "no remote named fork"; return 0; }
    local rc=0
    GIT_TERMINAL_PROMPT=0 git -C "$REPO" ls-remote --exit-code fork refs/heads/local > /dev/null || rc=$?
    case $rc in
        0) GIT_TERMINAL_PROMPT=0 git -C "$REPO" fetch --quiet fork local \
               || echo "could not fetch fork/local; using the state of the last fetch" ;;
        2) FORK_STATE=missing
           echo "the fork has no branch local yet" ;;
        *) echo "could not reach the fork (git ls-remote exit $rc); using the state of the last fetch" ;;
    esac
}
mogsafe_check() { # "name:commit"...: the commits that run or will run
    local tip name rev list fork_rev
    local tips=() not=(--not origin/base)
    fork_fetch
    for tip in "$@"; do
        name=${tip%:*} rev=${tip##*:}
        if [ -n "$rev" ] && git -C "$REPO" cat-file -e "$rev^{commit}" 2> /dev/null; then
            echo "checked: $name $(git -C "$REPO" rev-parse --short=10 "$rev")"
            tips+=("$rev")
        else
            echo "not checked: $name (${rev:-no commit}, not a commit of $REPO)"
        fi
    done
    [ "${#tips[@]}" -gt 0 ] || { echo "  nothing to check"; return 0; }
    if [ "$FORK_STATE" = missing ]; then
        echo "nothing is on the fork; listing every commit with captures"
    elif fork_rev=$(git -C "$REPO" rev-parse -q --verify "refs/remotes/fork/local^{commit}"); then
        echo "fork/local is $(git -C "$REPO" log -1 --format='%h %ci' "$fork_rev")"
        not+=("$fork_rev")
    else
        echo "fork state unknown: refs/remotes/fork/local does not exist; listing every commit with captures"
    fi
    list=$(git -C "$REPO" log --format='%h%x09%at%x09%as%x09%(trailers:key=Mogsafe-Captures,valueonly,separator=%x2C )%x09%s' \
        "${tips[@]}" "${not[@]}" | awk -F '\t' '$4 != ""') || { echo "  could not list the commits"; return 0; }
    if [ -z "$list" ]; then
        echo "  none"
        return 0
    fi
    printf '%s\n' "$list" | awk -F '\t' -v now="$(date +%s)" -v limit="$MOGSAFE_WARN_DAYS" '{
        days = int((now - $2) / 86400)
        print "  " $1 " " $3 " captures " $4 ": " $5
        if (days > limit)
            print "  WARNING: " $1 " was authored " days " days ago; publish it on the fork before the 30 days of Mogsafe'"'"'s terms run out"
    }'
}

if [ "$RECORD_STATE" = 1 ]; then
    # Read from the running map container, not from this shell: the compose files are the
    # ones it was started with (compose's config_files label), so a live server already on
    # docker-compose.local.yml rolls back to that, with its own image.
    MAP=$(live_map)
    [ -n "$MAP" ] || die "no running map container of $LIVE_PROJECT: nothing to roll back to"
    PREV_HEAD=$(git -C "$LIVE_DIR" rev-parse HEAD)
    PREV_BRANCH=$(git -C "$LIVE_DIR" symbolic-ref -q --short HEAD || true) # empty: detached
    PREV_IMAGE=$(docker inspect --format '{{.Image}}' "$MAP")
    PREV_TAG=$(docker inspect --format '{{.Config.Image}}' "$MAP")
    FILES=$(docker inspect --format '{{ index .Config.Labels "com.docker.compose.project.config_files" }}' "$MAP")
    for v in PREV_HEAD PREV_IMAGE PREV_TAG FILES; do
        [ -n "${!v}" ] || die "could not read $v of the live map container"
    done
    PREV_COMPOSE_FILE=""
    for f in $(printf '%s' "$FILES" | tr ',' ' '); do
        PREV_COMPOSE_FILE="${PREV_COMPOSE_FILE:+$PREV_COMPOSE_FILE:}$(realpath --relative-to="$LIVE_DIR" "$f")"
    done
    PREV_LSB_IMAGE=""
    case ":$PREV_COMPOSE_FILE:" in *:docker-compose.local.yml:*) PREV_LSB_IMAGE=$PREV_TAG ;; esac
    STATE="$BACKUP_DIR/switch-$STAMP.env"
    printf '%s\n' "PREV_BRANCH=$PREV_BRANCH" "PREV_HEAD=$PREV_HEAD" "PREV_IMAGE=$PREV_IMAGE" "PREV_TAG=$PREV_TAG" \
        "PREV_COMPOSE_FILE=$PREV_COMPOSE_FILE" "PREV_LSB_IMAGE=$PREV_LSB_IMAGE" > "$STATE"
    # stdout is only the path (the switch steps capture it); the list goes to stderr.
    {
        echo "Mogsafe captures not yet on the fork:"
        mogsafe_check "live checkout:$PREV_HEAD" "running map image:$(map_revision "$MAP")"
    } >&2
    echo "$STATE"
    exit 0
fi

if [ "$BACKUP_ONLY" = 1 ]; then
    backup_live manual
    exit 0
fi

free_gb() { df --output=avail -BG "$1" | tail -n 1 | tr -dc 0-9; }
for d in "$HOME" /var/lib/docker; do
    [ -d "$d" ] || continue
    [ "$(free_gb "$d")" -ge "$MIN_FREE_GB" ] || die "less than $MIN_FREE_GB GB free on $d"
done

BRANCH=$(git -C "$REPO" symbolic-ref --short HEAD)
[ -z "$(git -C "$REPO" status --porcelain --untracked-files=no)" ] || die "$REPO has uncommitted changes"

# ---------------------------------------------------------------------------------------
step "1. upstream"
OLD_BASE=$(git -C "$REPO" merge-base HEAD origin/base)
[ "$NO_FETCH" = 1 ] || git -C "$REPO" fetch origin
NEW_BASE=$(git -C "$REPO" rev-parse origin/base)
echo "our base   $(git -C "$REPO" log -1 --format='%h %ci %s' "$OLD_BASE")"
echo "upstream   $(git -C "$REPO" log -1 --format='%h %ci %s' "$NEW_BASE")"
echo "ahead by   $(git -C "$REPO" rev-list --count "$OLD_BASE..$NEW_BASE") commits" \
    "($(git -C "$REPO" rev-list --no-merges --count "$OLD_BASE..$NEW_BASE") without merges)"
show_value() { # file, pattern: the line in the old and the new base
    local a b
    # Empty when the file or the line is not there (renamed upstream): a report, not a stop.
    a=$(git -C "$REPO" show "$OLD_BASE:$1" 2>/dev/null | grep -m1 -E "$2" | sed 's/^ *//' || true)
    b=$(git -C "$REPO" show "$NEW_BASE:$1" 2>/dev/null | grep -m1 -E "$2" | sed 's/^ *//' || true)
    if [ "$a" = "$b" ]; then echo "  unchanged  $b"; else echo "  CHANGED    $a"; echo "         -> $b"; fi
}
echo "xiloader version (src/login/auth_session.h):"
show_value src/login/auth_session.h 'SupportedXiloaderVersion ='
echo "client version (settings/default/login.lua):"
show_value settings/default/login.lua 'CLIENT_VER ='
echo "new DB migrations (tools/migrations):"
git -C "$REPO" diff --name-only --diff-filter=A "$OLD_BASE" "$NEW_BASE" -- tools/migrations | sed 's/^/  /'
echo "changed SQL files: $(git -C "$REPO" diff --name-only "$OLD_BASE" "$NEW_BASE" -- sql | wc -l)"
echo "changes in login, map networking and crypto (files):"
git -C "$REPO" diff --stat=100 "$OLD_BASE" "$NEW_BASE" -- src/login src/common/blowfish.cpp \
    src/common/md52.cpp src/map/map_networking.cpp src/map/map_session.cpp src/map/packet_system.cpp \
    | sed 's/^/  /'
echo "commits that name keys, login, TLS or versions:"
git -C "$REPO" log --no-merges --format='  %h %s' "$OLD_BASE..$NEW_BASE" \
    | grep -iE 'key|blowfish|login|lobby|tls|xiloader|version|handshake|cipher|0x00a' || true

# ---------------------------------------------------------------------------------------
step "2. merge origin/base into $BRANCH"
# A merge, not a rebase: our commits keep their ids, so an image's revision label, the
# live checkout's HEAD and the commits published on the fork stay valid after an update.
# The live checkout runs branch local and the switch fast-forwards it to the image's commit,
# so what is built must contain local: local itself, or (while the live checkout holds
# local, and git lets only one worktree hold a branch) a branch made from it.
if [ "$ANY_BRANCH" = 1 ]; then
    echo "building $BRANCH (--any-branch); the switch refuses unless it contains local"
elif ! git -C "$REPO" rev-parse -q --verify refs/heads/local > /dev/null; then
    die "there is no branch local; build local or a branch made from it (or pass --any-branch)"
elif [ "$BRANCH" != local ]; then
    git -C "$REPO" merge-base --is-ancestor local HEAD \
        || die "$BRANCH does not contain branch local; build local or a branch made from it (or pass --any-branch)"
    echo "building $BRANCH, which contains local; the switch fast-forwards local to the image's commit"
fi
if [ "$NO_MERGE" = 1 ]; then
    echo "skipped (--no-merge)"
elif [ "$OLD_BASE" = "$NEW_BASE" ]; then
    echo "already contains origin/base; nothing to merge"
elif [ "$REPO" = "$LIVE_DIR" ]; then
    # The live services bind-mount files of this checkout (settings/map.lua and, in
    # docker-compose.yml, scripts/globals/moghouse.lua); a merge here changes them under
    # the running server.
    die "refusing to merge in the live checkout $LIVE_DIR; run this from a separate worktree"
else
    git -C "$REPO" merge --no-edit -m "Merge upstream origin/base $(git -C "$REPO" rev-parse --short=10 "$NEW_BASE") into $BRANCH" \
        origin/base || {
        # No MERGE_HEAD: git refused before merging (its message is above), nothing to undo.
        if git -C "$REPO" rev-parse -q --verify MERGE_HEAD > /dev/null; then
            git -C "$REPO" merge --abort
        fi
        die "merging origin/base failed (a conflict, or git's message above); $BRANCH is unchanged. Resolve by hand."
    }
fi
OURS=$(git -C "$REPO" rev-list --no-merges --count "origin/base..HEAD")
echo "our commits on top of upstream ($OURS, merges not listed):"
git -C "$REPO" log --no-merges --format='  %h %s' origin/base..HEAD
# The switch fast-forwards the live checkout to the image's commit: a commit made there and
# missing from the build would be dropped, so refuse before building.
LIVE_HEAD=$(git -C "$LIVE_DIR" rev-parse HEAD)
live_in() { # commit, what it is
    git -C "$REPO" merge-base --is-ancestor "$LIVE_HEAD" "$1" \
        || die "the live checkout's HEAD $(git -C "$REPO" rev-parse --short=10 "$LIVE_HEAD") is not in $2; merge it in first"
}
[ -n "$IMAGE" ] || live_in HEAD "$BRANCH"
echo "Mogsafe captures not yet on the fork:"
mogsafe_check "HEAD of $BRANCH:$(git -C "$REPO" rev-parse HEAD)" "live checkout:$LIVE_HEAD" \
    "running map image:$(map_revision "$(live_map)")"

# ---------------------------------------------------------------------------------------
step "3. image"
if [ -n "$IMAGE" ]; then
    docker image inspect "$IMAGE" > /dev/null || die "no image $IMAGE"
    echo "using $IMAGE (--image)"
else
    IMAGE="lsb-local:$(git -C "$REPO" rev-parse --short=10 HEAD)"
    # Waits while another build holds the builder (lock.sh) and says which one.
    LSB_WORK_DIR="$WORK" LSB_BUILD_MEMORY="$BUILD_MEMORY" LSB_BUILD_CPUS="$BUILD_CPUS" \
        "$HERE/build-image.sh" "$REPO" "$BRANCH" || die "building $IMAGE failed"
fi
# The commit the image was built from, from its label: an --image may be older than HEAD.
IMAGE_REV=$(docker image inspect --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}' "$IMAGE")
git -C "$REPO" cat-file -e "${IMAGE_REV:-none}^{commit}" 2> /dev/null \
    || die "$IMAGE has no org.opencontainers.image.revision label naming a commit of $REPO"
IMAGE_REV_SHORT=$(git -C "$REPO" rev-parse --short=10 "$IMAGE_REV")
echo "image revision $IMAGE_REV_SHORT $(git -C "$REPO" log -1 --format=%s "$IMAGE_REV")"
live_in "$IMAGE_REV" "$IMAGE"
IMAGE_SAFE=$(printf '%s' "$IMAGE" | tr -c 'A-Za-z0-9._-' '_')

# ---------------------------------------------------------------------------------------
step "4. backup of the live database"
backup_live "pre-$IMAGE_SAFE"

# ---------------------------------------------------------------------------------------
step "5. migrations on a copy"
export LSB_IMAGE="$IMAGE" LSB_LIVE_DIR="$LIVE_DIR"
tc() { docker compose -f "$TEST_COMPOSE" "$@"; }
tc_sql() { docker exec -i -e MYSQL_PWD "$(tc ps -q database)" mariadb -uxiadmin xidb "$@"; }
# A project kept with --keep-test outlives this script and its lock; this marker says whose
# it is, so the next run does not remove it.
KEPT_MARK="$LSB_LOCK_DIR/test-project.kept"
cleanup_test() {
    if [ "$KEEP_TEST" = 1 ]; then
        printf '%s\n' "kept by lsb-update.sh --keep-test (pid $$) at $(date '+%F %T'), testing $IMAGE from $REPO" \
            > "$KEPT_MARK"
        echo "test project left running; later runs refuse to start until it is removed with:"
        echo "  LSB_IMAGE=$IMAGE LSB_LIVE_DIR=$LIVE_DIR LSB_DB_PASSWORD=... docker compose -f $TEST_COMPOSE down -v"
    else
        tc down -v --remove-orphans > /dev/null 2>&1 || true
    fi
}
test_project_left() { # containers or volumes of the test project, one id a line
    docker ps -aq --filter "label=com.docker.compose.project=$TEST_PROJECT"
    docker volume ls -q --filter "label=com.docker.compose.project=$TEST_PROJECT"
}
# One test project for every run: hold it from its removal here until this script exits.
lock_take test-project "test project lsb-test for $IMAGE from $REPO (lsb-update.sh pid $$, started $(date '+%F %T'))"
if [ -z "$(test_project_left)" ]; then
    # Its owner removed it, or nothing was kept.
    rm -f -- "$KEPT_MARK"
elif [ "$REPLACE_TEST" = 1 ]; then
    echo "removing the test project that is still there (--replace-test): $(cat "$KEPT_MARK" 2> /dev/null \
        || echo 'no marker: left by a stopped run, or started by another script')"
else
    die "the test project $TEST_PROJECT is still there: $(cat "$KEPT_MARK" 2> /dev/null \
        || echo 'no marker: left by a stopped run, or started by another script'). Remove it with
  LSB_IMAGE=<its image> LSB_LIVE_DIR=$LIVE_DIR LSB_DB_PASSWORD=... docker compose -f $TEST_COMPOSE down -v
or run again with --replace-test to remove it here"
fi
tc down -v --remove-orphans > /dev/null 2>&1 || true
rm -f -- "$KEPT_MARK"
trap cleanup_test EXIT
tc up -d --wait database > /dev/null
zcat "$BACKUP" | tc_sql
# dbtool's protected tables hold the player data; they must keep every row.
PLAYER_TABLES=$(docker run --rm --entrypoint python "$IMAGE" -I -c \
    'import re;s=open("/server/tools/dbtool.py").read();b=s[s.index("player_data = ["):];b=b[:b.index("]")];print(" ".join(t[:-4] for t in re.findall(r"\"([a-z0-9_]+\.sql)\"",b)))')
snapshot() { # name: one schema file per table, and the row count of each player table
    rm -rf -- "$WORK/schema-$1"
    mkdir -p "$WORK/schema-$1"
    docker exec -e MYSQL_PWD "$(tc ps -q database)" mariadb-dump -uxiadmin --no-data \
        --skip-comments --skip-dump-date xidb | sed 's/ AUTO_INCREMENT=[0-9]*//' \
        | awk -v dir="$WORK/schema-$1" '/^CREATE TABLE `/ { split($0, a, "`"); f = dir "/" a[2] ".sql" }
            f { print > f } /^\) ENGINE=/ { close(f); f = "" }'
    for t in $PLAYER_TABLES; do
        printf '%s ' "$t"
        tc_sql -N -e "SELECT COUNT(*) FROM \`$t\`" 2> /dev/null || echo missing
    done | sort > "$WORK/rows-$1.txt"
}
snapshot before
MIGRATE_LOG="$WORK/dbtool-$STAMP.log"
START=$(date +%s)
tc run --rm setup_database > "$MIGRATE_LOG" 2>&1 || { cat "$MIGRATE_LOG"; die "dbtool update failed on the copy"; }
echo "dbtool update took $(( $(date +%s) - START )) s (log: $MIGRATE_LOG)"
grep -iE 'migration|error|warning' "$MIGRATE_LOG" | sed 's/\x1b\[[0-9;]*m//g; s/^/  /' || true
snapshot after
echo "schema changes on the copy (table: column lines removed -, added +):"
CHANGES=0
for f in "$WORK"/schema-before/*.sql "$WORK"/schema-after/*.sql; do basename "$f" .sql; done | sort -u \
    > "$WORK/schema-tables.txt"
while read -r t; do
    b="$WORK/schema-before/$t.sql" a="$WORK/schema-after/$t.sql"
    if [ ! -f "$b" ]; then echo "  $t: new table"; CHANGES=1
    elif [ ! -f "$a" ]; then echo "  $t: dropped"; CHANGES=1
    elif ! cmp -s "$b" "$a"; then
        CHANGES=1
        { diff "$b" "$a" || true; } | grep -E '^[<>]' | sed "s/^</  $t: -/; s/^>/  $t: +/"
    fi
done < "$WORK/schema-tables.txt"
[ "$CHANGES" = 1 ] || echo "  none"
echo "player-table rows that changed (table before -> after):"
join "$WORK/rows-before.txt" "$WORK/rows-after.txt" | awk '$2 != $3 { print "  " $1 " " $2 " -> " $3; n++ } END { if (!n) print "  none" }'
# A loss is a protected table with fewer rows or gone, or any table dropped. A new table
# (a protected one LSB added, at 0 rows) is not.
LOSSES=$(join "$WORK/rows-before.txt" "$WORK/rows-after.txt" | awk '
    $2 == "missing" { next }
    $3 == "missing" { print "  " $1 ": protected table gone (" $2 " rows)"; next }
    $3 + 0 < $2 + 0 { print "  " $1 ": " $2 " -> " $3 " rows" }')
DROPPED=$(while read -r t; do
    [ -f "$WORK/schema-before/$t.sql" ] && [ ! -f "$WORK/schema-after/$t.sql" ] && echo "  $t: table dropped"
done < "$WORK/schema-tables.txt"; true)
if [ -n "$LOSSES$DROPPED" ]; then
    echo "data the migrations remove on the copy:"
    printf '%s\n' "$LOSSES" "$DROPPED" | grep -v '^$'
    [ "$ACCEPT_DATA" = 1 ] || die "the migrations remove data (above); check each, then run again with --accept-data-changes"
    echo "accepted (--accept-data-changes)"
fi

# The copy must send clients to the test map server, not the live one.
tc_sql -e "UPDATE zone_settings SET zoneport = $TEST_MAP_PORT WHERE zoneport = 54230"

# ---------------------------------------------------------------------------------------
step "6. test server"
tc up -d connect search world map > /dev/null
START=$(date +%s)
until tc logs map 2>&1 | grep -q 'The map-server is ready'; do
    [ "$(tc ps -q map)" ] || { tc logs map | tail -n 30; die "the test map server exited"; }
    [ $(( $(date +%s) - START )) -lt 600 ] || { tc logs map | tail -n 30; die "the test map server did not get ready in 600 s"; }
    sleep 5
done
echo "test map server ready after $(( $(date +%s) - START )) s"
for s in connect search world map; do
    n=$(tc logs "$s" 2>&1 | grep -ciE '\[(error|critical)\]' || true)
    echo "  $s: $n error lines"
done

if [ -n "${KULUU_BIN:-}" ]; then
    KLOG="$WORK/kuluu-$STAMP.log"
    echo "logging the test character in through $KULUU_BIN (stderr: $KLOG)"
    set +e
    # kuluu's headless events are JSON lines tagged "type" (kuluu-session state.rs AgentEvent);
    # `connected` comes once the map server has taken the character in. Only grep seeing it
    # counts: kuluu's own status is the timeout's or SIGPIPE's after grep has quit.
    ACCOUNT=${KULUU_ACCOUNT:-LSB_TEST}
    FFXI_USER=$(secret "${ACCOUNT}_USER") FFXI_PASS=$(secret "${ACCOUNT}_PASS") FFXI_CHAR=$(secret "${ACCOUNT}_CHAR") \
        timeout "${KULUU_TIMEOUT:-120}" "$KULUU_BIN" --server 127.0.0.1 --auth-port 64231 \
        --data-port 64230 --view-port 64001 play --headless < /dev/null 2> "$KLOG" \
        | grep -m1 -F '"type":"connected"' > /dev/null
    STATUSES=("${PIPESTATUS[@]}")
    set -e
    if [ "${STATUSES[1]}" = 0 ]; then
        echo "  login reached the map server"
    else
        echo "  login FAILED (kuluu exit ${STATUSES[0]}, no connected event); last lines of $KLOG:"
        tail -n 15 "$KLOG" | sed 's/^/    /'
        die "the test character did not log in"
    fi
fi

# ---------------------------------------------------------------------------------------
step "7. Mogsafe captures not yet on the fork"
# The image's commits as well as HEAD's: an --image may be older or newer than HEAD.
mogsafe_check "image $IMAGE:$IMAGE_REV" "HEAD of $BRANCH:$(git -C "$REPO" rev-parse HEAD)" \
    "live checkout:$LIVE_HEAD" "running map image:$(map_revision "$(live_map)")"

# ---------------------------------------------------------------------------------------
step "8. switch steps for the live server (not run)"
LIVE_BRANCH=$(git -C "$LIVE_DIR" symbolic-ref -q --short HEAD || true)
if [ "$REPO" = "$LIVE_DIR" ]; then
    MOVE="  # the live directory is this checkout: nothing to move"
else
    # Only forward: git refuses when local holds a commit the image lacks.
    MOVE="  git merge-base --is-ancestor HEAD local && git switch local && git merge --ff-only $IMAGE_REV_SHORT"
fi
if [ "$LIVE_BRANCH" != local ] && [ "$REPO" != "$LIVE_DIR" ]; then
    cat <<EOF
One-time migration: the live checkout is on ${LIVE_BRANCH:-a detached HEAD}, not on local. From now on
it runs branch local (the published one) and base only mirrors origin/base. The switch steps
below move it: the first command of the git line checks that local contains the live HEAD.
EOF
    if [ "$BRANCH" = local ]; then
        cat <<EOF
This worktree has local checked out, and git lets only one worktree hold a branch. Before
the switch, free it (no file changes):
  git -C $REPO switch --detach
and build later updates from a branch made from local, for example:  git switch -c local-update local
EOF
    fi
    cat <<EOF
After the switch, base holds our commits; they are all on local. To make base a mirror again:
  cd $LIVE_DIR && git merge-base --is-ancestor base local && git branch -f base origin/base

EOF
fi
cat <<EOF
Image $IMAGE, built from $IMAGE_REV_SHORT.
Check first that nobody is playing:  ps -eo pid,comm | grep -E 'UnrealEditor|kuluu'

  cd $LIVE_DIR
  export LSB_DB_PASSWORD=\$(grep '^LSB_DB_PASSWORD=' ~/.config/secrets/environment.env | cut -d= -f2-)
  # Before anything changes: what the rollback goes back to. Stop here if this fails.
  # Note the full path it prints; a new shell has no \$SWITCH_STATE.
  SWITCH_STATE=\$($HERE/lsb-update.sh --record-state) && echo "state file: \$SWITCH_STATE" && cat "\$SWITCH_STATE"
$MOVE
  export LSB_IMAGE=$IMAGE
  export COMPOSE_FILE=docker-compose.yml:docker-compose.local.yml
  docker compose stop map world search connect          # downtime starts; database keeps running
  $HERE/lsb-update.sh --backup-only   # exact dump, nothing writes now; note its path
  docker compose run --rm setup_database                 # dbtool update + migrations on the live DB
  docker compose up -d --no-deps connect search world map
  docker compose logs -f map                             # wait for "The map-server is ready"

Rollback, in this order (the migrations can drop tables the old image reads, and the old
docker-compose.yml mounts this tree's scripts/globals/moghouse.lua into the old image):
  SWITCH_STATE=<the state file's full path, printed by --record-state>
  cd $LIVE_DIR && . "\$SWITCH_STATE"
  docker compose stop map world search connect
  export MYSQL_PWD=\$LSB_DB_PASSWORD
  zcat <the dump from --backup-only> | docker exec -i -e MYSQL_PWD \$(docker compose ps -q database) mariadb -uxiadmin
  # The old branch at its old commit, and so the old tree, its moghouse.lua included. When
  # PREV_BRANCH is local, this moves local back; the image's commits stay on the update branch.
  if [ -n "\$PREV_BRANCH" ]; then git switch "\$PREV_BRANCH" && git reset --keep "\$PREV_HEAD"; else git switch --detach "\$PREV_HEAD"; fi
  export COMPOSE_FILE="\$PREV_COMPOSE_FILE" LSB_IMAGE="\$PREV_LSB_IMAGE"   # the files and image it ran with
  [ -n "\$LSB_IMAGE" ] || unset LSB_IMAGE
  [ "\$(docker image inspect --format '{{.Id}}' "\$PREV_TAG" 2>/dev/null)" = "\$PREV_IMAGE" ] || docker tag "\$PREV_IMAGE" "\$PREV_TAG"
  docker compose up -d --no-deps connect search world map
  Client side: a kuluu built from this LSB era first reports xiloader 3.0. Against the old
  server it signs in again with the version the refusal names (2.2), and its lobby falls back
  to plain TCP when the server does not answer TLS (kuluu-session auth_client.rs exchange_json,
  lobby_client.rs connect). A kuluu without these needs
  FFXI-unreal's XiloaderVersion set to 2.2.0 (Project Settings > FFXI Server) or the old kuluu
  rebuilt, and xiloader_version 2.2.0 in ~/.config/kuluu/launcher.json. Put the previous kuluu
  install back if it was replaced.
EOF

#!/usr/bin/env bash
# Bring this fork up to upstream LandSandBoat and prepare a local server image, without
# touching the live services:
#
#   1. fetch origin and report what upstream changed since our base
#   2. merge origin/base into the current branch (normally `local`), in this worktree; our
#      commits keep their ids, so the image label below always names a commit that exists
#   3. build docker/ubuntu.Dockerfile as lsb-local:<short hash>
#   4. mysqldump the live database to a dated file
#   5. load that dump into a separate test project (tools/lsb-local/docker-compose.test.yml),
#      run dbtool's update and migrations on the copy, and report what changed
#   6. start the test server; with KULUU_BIN set, log the test character in through it
#   7. list the commits with a Mogsafe-Captures: trailer that are not on fork/local yet, and
#      warn for each authored more than 25 days ago (Mogsafe's terms: publish within 30 days
#      of running on a server); the script never pushes
#   8. remove the test project and print the commands that switch the live server
#
# Usage: tools/lsb-local/lsb-update.sh [--no-fetch] [--no-merge] [--image TAG] [--keep-test]
#        tools/lsb-local/lsb-update.sh --backup-only
#        tools/lsb-local/lsb-update.sh --record-state
#
#   --no-fetch     use origin/base as it is
#   --no-merge     build the current HEAD as it is (--no-rebase is the old name, still accepted)
#   --image TAG    skip the build and test an existing image
#   --keep-test    leave the test project running (remove it later with the printed command)
#   --accept-data-changes  go on to step 7 although the copy lost player rows or tables
#   --backup-only  only write a dump of the live database (step 4) and print its path
#   --record-state only write what the rollback goes back to (live HEAD, the map container's
#                  image, tag and compose files) to a state file and print its path; fails
#                  when a value cannot be read
#
# Environment (all optional):
#   LSB_LIVE_DIR      live server directory (default: the main worktree of this repository)
#   LSB_BACKUP_DIR    where dumps go (default: ~/Code/ThirdParty/Games/FFXI-REA/backups/lsb-db)
#   LSB_WORK_DIR      build context and logs (default: <repo>/../lsb-update-work)
#   LSB_BUILD_MEMORY  memory limit of the build container (default: 10g)
#   LSB_BUILD_CPUS    CPUs of the build container, as a cpuset (default: 0-3; also sets -j)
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

NO_FETCH=0 NO_MERGE=0 KEEP_TEST=0 BACKUP_ONLY=0 RECORD_STATE=0 ACCEPT_DATA=0 IMAGE=""
while [ $# -gt 0 ]; do
    case "$1" in
        --no-fetch) NO_FETCH=1 ;;
        --no-merge|--no-rebase) NO_MERGE=1 ;;
        --keep-test) KEEP_TEST=1 ;;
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
LIVE_DIR=${LSB_LIVE_DIR:-$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")}
LIVE_PROJECT=$(basename "$LIVE_DIR")
BACKUP_DIR=${LSB_BACKUP_DIR:-$HOME/Code/ThirdParty/Games/FFXI-REA/backups/lsb-db}
WORK=${LSB_WORK_DIR:-$(dirname "$REPO")/lsb-update-work}
BUILD_MEMORY=${LSB_BUILD_MEMORY:-10g}
BUILD_CPUS=${LSB_BUILD_CPUS:-0-3}
SECRETS=$HOME/.config/secrets/environment.env
BUILDER=lsb-local-builder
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

if [ "$RECORD_STATE" = 1 ]; then
    # Read from the running map container, not from this shell: the compose files are the
    # ones it was started with (compose's config_files label), so a live server already on
    # docker-compose.local.yml rolls back to that, with its own image.
    MAP=$(docker ps -q --filter "label=com.docker.compose.project=$LIVE_PROJECT" \
        --filter label=com.docker.compose.service=map)
    [ -n "$MAP" ] || die "no running map container of $LIVE_PROJECT: nothing to roll back to"
    PREV_HEAD=$(git -C "$LIVE_DIR" rev-parse HEAD)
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
    printf '%s\n' "PREV_HEAD=$PREV_HEAD" "PREV_IMAGE=$PREV_IMAGE" "PREV_TAG=$PREV_TAG" \
        "PREV_COMPOSE_FILE=$PREV_COMPOSE_FILE" "PREV_LSB_IMAGE=$PREV_LSB_IMAGE" > "$STATE"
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
    a=$(git -C "$REPO" show "$OLD_BASE:$1" 2>/dev/null | grep -m1 -E "$2" | sed 's/^ *//')
    b=$(git -C "$REPO" show "$NEW_BASE:$1" 2>/dev/null | grep -m1 -E "$2" | sed 's/^ *//')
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

# ---------------------------------------------------------------------------------------
step "3. image"
if [ -n "$IMAGE" ]; then
    docker image inspect "$IMAGE" > /dev/null || die "no image $IMAGE"
    echo "using $IMAGE (--image)"
else
    SHA=$(git -C "$REPO" rev-parse --short=10 HEAD)
    IMAGE="lsb-local:$SHA"
    # A clone, not the worktree itself: the Dockerfile bind-mounts .git, and a worktree's
    # .git is a file pointing outside the build context (git describe then says "unknown").
    CTX="$WORK/ctx-$SHA" GITCTX="$WORK/gitctx-$SHA"
    rm -rf -- "$CTX" "$GITCTX"
    git clone --quiet --depth 1 --branch "$BRANCH" "file://$REPO" "$CTX"
    # The git layer's context: the same commit, without a working tree or a remote.
    git clone --quiet --depth 1 --no-checkout "file://$CTX" "$GITCTX"
    git -C "$GITCTX" remote remove origin
    if ! docker buildx inspect "$BUILDER" > /dev/null 2>&1; then
        # The build runs inside this container, so its limits are the build's limits.
        docker buildx create --name "$BUILDER" --driver docker-container \
            --driver-opt "memory=$BUILD_MEMORY" --driver-opt "memory-swap=$BUILD_MEMORY" \
            --driver-opt "cpuset-cpus=$BUILD_CPUS" > /dev/null
    fi
    LOG="$WORK/build-$SHA.log"
    echo "building $IMAGE (log: $LOG)"
    systemd-run --user --wait --collect --quiet --unit="lsb-image-build-$SHA" \
        --property=MemoryMax=2G --working-directory="$CTX" -- \
        bash -c "docker buildx build --builder $BUILDER --progress=plain \
            -f docker/ubuntu.Dockerfile --target service \
            --label org.opencontainers.image.revision=$(git -C "$REPO" rev-parse HEAD) \
            -t $IMAGE-nogit --load . > '$LOG' 2>&1" \
        || die "build failed; see $LOG"
    # A plain COPY on top of a local image, so the default builder (which sees local
    # images) does it, not the limited one.
    docker buildx build --builder default --quiet -f "$HERE/git-layer.Dockerfile" \
        --label "org.opencontainers.image.revision=$(git -C "$REPO" rev-parse HEAD)" \
        --build-arg "BASE_IMAGE=$IMAGE-nogit" -t "$IMAGE" "$GITCTX" > /dev/null \
        || die "git layer failed"
    docker rmi "$IMAGE-nogit" > /dev/null
    rm -rf -- "$CTX" "$GITCTX"
    docker run --rm --entrypoint git "$IMAGE" -C /server status > /dev/null \
        || die "git status fails in $IMAGE; dbtool would refuse to run"
    echo "built $IMAGE"
fi
# The commit the image was built from, from its label: an --image may be older than HEAD.
IMAGE_REV=$(docker image inspect --format '{{ index .Config.Labels "org.opencontainers.image.revision" }}' "$IMAGE")
git -C "$REPO" cat-file -e "${IMAGE_REV:-none}^{commit}" 2> /dev/null \
    || die "$IMAGE has no org.opencontainers.image.revision label naming a commit of $REPO"
IMAGE_REV_SHORT=$(git -C "$REPO" rev-parse --short=10 "$IMAGE_REV")
echo "image revision $IMAGE_REV_SHORT $(git -C "$REPO" log -1 --format=%s "$IMAGE_REV")"
IMAGE_SAFE=$(printf '%s' "$IMAGE" | tr -c 'A-Za-z0-9._-' '_')

# ---------------------------------------------------------------------------------------
step "4. backup of the live database"
backup_live "pre-$IMAGE_SAFE"

# ---------------------------------------------------------------------------------------
step "5. migrations on a copy"
export LSB_IMAGE="$IMAGE" LSB_LIVE_DIR="$LIVE_DIR"
tc() { docker compose -f "$TEST_COMPOSE" "$@"; }
tc_sql() { docker exec -i -e MYSQL_PWD "$(tc ps -q database)" mariadb -uxiadmin xidb "$@"; }
cleanup_test() {
    if [ "$KEEP_TEST" = 1 ]; then
        echo "test project left running; remove it with:"
        echo "  LSB_IMAGE=$IMAGE LSB_LIVE_DIR=$LIVE_DIR LSB_DB_PASSWORD=... docker compose -f $TEST_COMPOSE down -v"
    else
        tc down -v --remove-orphans > /dev/null 2>&1 || true
    fi
}
tc down -v --remove-orphans > /dev/null 2>&1 || true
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
# Changes made from Mogsafe data carry a "Mogsafe-Captures: <ids>" trailer; Mogsafe's terms
# require them published within 30 days of running on any server. This step only reads and
# warns: it fetches fork/local when it can and never pushes.
MOGSAFE_WARN_DAYS=25
FORK_REF=refs/remotes/fork/local
if [ "$NO_FETCH" = 0 ] && git -C "$REPO" remote get-url fork > /dev/null 2>&1; then
    git -C "$REPO" fetch --quiet fork local \
        || echo "  could not fetch fork/local; using the state of the last fetch"
fi
# The image's commits and the branch's: an --image may be older than HEAD.
UNPUBLISHED=(--not origin/base)
if FORK_REV=$(git -C "$REPO" rev-parse -q --verify "$FORK_REF^{commit}"); then
    echo "fork/local is $(git -C "$REPO" log -1 --format='%h %ci' "$FORK_REV")"
    UNPUBLISHED+=("$FORK_REV")
else
    echo "fork state unknown: $FORK_REF does not exist; listing every commit with captures"
fi
NOW=$(date +%s)
MOGSAFE=$(git -C "$REPO" log --format='%h%x09%at%x09%as%x09%(trailers:key=Mogsafe-Captures,valueonly,separator=%x2C )%x09%s' \
    "$IMAGE_REV" HEAD "${UNPUBLISHED[@]}" | awk -F '\t' '$4 != ""')
if [ -z "$MOGSAFE" ]; then
    echo "  none"
else
    printf '%s\n' "$MOGSAFE" | awk -F '\t' -v now="$NOW" -v limit="$MOGSAFE_WARN_DAYS" '{
        days = int((now - $2) / 86400)
        print "  " $1 " " $3 " captures " $4 ": " $5
        if (days > limit)
            print "  WARNING: " $1 " was authored " days " days ago; publish it on the fork before the 30 days of Mogsafe'"'"'s terms run out"
    }'
fi

# ---------------------------------------------------------------------------------------
step "8. switch steps for the live server (not run)"
if [ "$REPO" = "$LIVE_DIR" ]; then
    MOVE="  # the live directory is this checkout: nothing to move"
else
    MOVE="  git switch base && git reset --keep $IMAGE_REV_SHORT     # the tree the image was built from"
fi
cat <<EOF
Image $IMAGE, built from $IMAGE_REV_SHORT.
Check first that nobody is playing:  ps -eo pid,comm | grep -E 'UnrealEditor|kuluu'

  cd $LIVE_DIR
  export LSB_DB_PASSWORD=\$(grep '^LSB_DB_PASSWORD=' ~/.config/secrets/environment.env | cut -d= -f2-)
  # Before anything changes: what the rollback goes back to. Stop here if this fails.
  SWITCH_STATE=\$($HERE/lsb-update.sh --record-state) && cat "\$SWITCH_STATE"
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
  cd $LIVE_DIR && . "\$SWITCH_STATE"
  docker compose stop map world search connect
  export MYSQL_PWD=\$LSB_DB_PASSWORD
  zcat <the dump from --backup-only> | docker exec -i -e MYSQL_PWD \$(docker compose ps -q database) mariadb -uxiadmin
  git reset --keep "\$PREV_HEAD"                          # the old tree, its moghouse.lua included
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

#!/usr/bin/env bash
# Build docker/ubuntu.Dockerfile of a branch as lsb-local:<short hash>, with a depth-1 git
# repository at /server (git-layer.Dockerfile), in the builder container lsb-local-builder.
# This is step 3 of lsb-update.sh; run it directly to build an image without the rest.
#
# Builds take turns (lock.sh): a build waits, and says which build it waits for, while
# another holds the image-build lock or a build unit of a stopped script is still running.
# Build an image in lsb-local-builder only through this script; a `docker buildx build
# --builder lsb-local-builder` run by hand does not take the lock and can break, or be broken
# by, the build that holds it.
#
# Usage: tools/lsb-local/build-image.sh <repository> <branch>
#   The last line printed is "built lsb-local:<short hash>". The build log is
#   $LSB_WORK_DIR/build-<short hash>.log.
#
# Environment (all optional):
#   LSB_WORK_DIR      build context and logs (default: ~/Code/ffxi-reimagined/scratch/lsb-update)
#   LSB_BUILD_MEMORY  memory limit of the build container (default: 10g)
#   LSB_BUILD_CPUS    CPUs of the build container, as a cpuset (default: 0-3; also sets -j)
#   LSB_LOCK_DIR      where the lock files are (lock.sh)

set -euo pipefail

die() { echo "build-image: $*" >&2; exit 1; }

[ $# = 2 ] || die "usage: $0 <repository> <branch>"
REPO=$(git -C "$1" rev-parse --show-toplevel) || die "$1 is not a git repository"
BRANCH=$2
HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=tools/lsb-local/lock.sh
. "$HERE/lock.sh"
WORK=${LSB_WORK_DIR:-$HOME/Code/ffxi-reimagined/scratch/lsb-update}
BUILD_MEMORY=${LSB_BUILD_MEMORY:-10g}
BUILD_CPUS=${LSB_BUILD_CPUS:-0-3}
BUILDER=lsb-local-builder

REV=$(git -C "$REPO" rev-parse -q --verify "refs/heads/$BRANCH^{commit}") || die "no branch $BRANCH in $REPO"
SHA=$(git -C "$REPO" rev-parse --short=10 "$REV")
IMAGE="lsb-local:$SHA"
mkdir -p "$WORK"

# Held until this script exits. It covers the build context too: two builds of one commit
# use the same directories, unit name and image tags.
lock_take image-build "$IMAGE from $REPO branch $BRANCH (build-image.sh pid $$, started $(date '+%F %T'))"
wait_build_units

# A clone, not the worktree itself: the Dockerfile bind-mounts .git, and a worktree's
# .git is a file pointing outside the build context (git describe then says "unknown").
CTX="$WORK/ctx-$SHA" GITCTX="$WORK/gitctx-$SHA"
rm -rf -- "$CTX" "$GITCTX"
git clone --quiet --depth 1 --branch "$BRANCH" "file://$REPO" "$CTX"
[ "$(git -C "$CTX" rev-parse HEAD)" = "$REV" ] || die "branch $BRANCH moved while it was cloned"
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
        --label org.opencontainers.image.revision=$REV \
        -t $IMAGE-nogit --load . > '$LOG' 2>&1" \
    || die "build failed; see $LOG"
# A plain COPY on top of a local image, so the default builder (which sees local
# images) does it, not the limited one.
docker buildx build --builder default --quiet -f "$HERE/git-layer.Dockerfile" \
    --label "org.opencontainers.image.revision=$REV" \
    --build-arg "BASE_IMAGE=$IMAGE-nogit" -t "$IMAGE" "$GITCTX" > /dev/null \
    || die "git layer failed"
docker rmi "$IMAGE-nogit" > /dev/null
rm -rf -- "$CTX" "$GITCTX"
docker run --rm --entrypoint git "$IMAGE" -C /server status > /dev/null \
    || die "git status fails in $IMAGE; dbtool would refuse to run"
echo "built $IMAGE"

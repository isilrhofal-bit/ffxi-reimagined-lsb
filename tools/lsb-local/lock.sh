# Locks shared by every script of tools/lsb-local that builds an image or runs the test
# project. Sourced, not run.
#
# Two image builds in the builder container lsb-local-builder share BuildKit's cache mount
# /xiadmin/build (docker/ubuntu.Dockerfile): one build's `cmake --fresh` rewrites
# cmake_pch.hxx.gch while the other build's compiler has it mapped, and that compiler dies
# with "internal compiler error: Bus error". Both builds also share the builder container's
# memory and CPU limits. So builds take turns: build-image.sh holds the lock "image-build"
# from before it prepares its build context until the image is loaded.
#
# The test project lsb-test (docker-compose.test.yml) has one fixed name and fixed ports, and
# lsb-update.sh starts by removing it; two runs at once would remove each other's test
# database. lsb-update.sh holds the lock "test-project" from that removal to its exit.
#
# The locks are flock(1) locks on files in $LSB_LOCK_DIR (default
# ${XDG_STATE_HOME:-~/.local/state}/lsb-local), the same directory for every worktree and
# every LSB_WORK_DIR. A lock is released when the process that took it and its children
# have exited, however they exit, and its file names the holder for whoever waits.

LSB_LOCK_DIR=${LSB_LOCK_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/lsb-local}
LSB_LOCK_POLL=${LSB_LOCK_POLL:-15} # seconds between checks while waiting

# lock_take NAME HOLDER: wait until $LSB_LOCK_DIR/NAME.lock is free, then hold it until this
# process has exited, and with it every child that inherited the descriptor (the
# systemd-run client of a build, for one). HOLDER describes this run for whoever waits on it.
# While it waits it prints which run holds the lock, again whenever the holder changes.
lock_take() {
    local name=$1 holder=$2 file fd current shown="" start
    file="$LSB_LOCK_DIR/$name.lock"
    mkdir -p "$LSB_LOCK_DIR"
    # Opened for appending: opening must not truncate the holder's name.
    exec {fd}>> "$file"
    start=$(date +%s)
    while ! flock -n "$fd"; do
        current=$(head -c 1000 "$file" 2> /dev/null | tr '\n' ' ')
        current=${current% }
        [ -n "$current" ] || current="a run that has not written its name yet"
        if [ "$current" != "$shown" ]; then
            echo "lsb-local: waiting for the $name lock ($file), held by: $current"
            shown=$current
        fi
        flock -w "$LSB_LOCK_POLL" "$fd" && break
    done
    [ -z "$shown" ] || echo "lsb-local: took the $name lock after $(( $(date +%s) - start )) s"
    # The same file, so the same lock: a write through a new descriptor keeps the inode.
    printf '%s\n' "$holder" > "$file"
}

# wait_build_units: wait until no lsb-image-build-* user unit is active. A build started by a
# script that was then stopped keeps running in its unit after the lock was released with
# that script; the next build must not start beside it. Call with the image-build lock held.
wait_build_units() {
    local units shown=""
    while units=$(systemctl --user list-units --plain --no-legend --all \
            --state=active,activating,deactivating 'lsb-image-build-*' | awk '{ print $1 }' \
            | paste -sd ' '); [ -n "$units" ]; do
        if [ "$units" != "$shown" ]; then
            echo "lsb-local: waiting for the build unit(s) $units, left running by a build whose script stopped"
            shown=$units
        fi
        sleep "$LSB_LOCK_POLL"
    done
}

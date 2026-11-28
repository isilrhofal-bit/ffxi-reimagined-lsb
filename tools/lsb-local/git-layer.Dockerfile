# Adds a depth-1 git repository at /server to an image built from docker/ubuntu.Dockerfile.
# tools/dbtool.py refuses to run unless `git status` works in /server, and it reads HEAD
# to name the release. Upstream images get this from the REPO_URL/COMMIT_SHA build
# arguments, which fetch from GitHub; our commits are not there, so lsb-update.sh builds
# this layer from a local shallow clone instead (the build context is that clone).
ARG BASE_IMAGE
FROM ${BASE_IMAGE}
COPY --chown=xiadmin:xiadmin .git /server/.git

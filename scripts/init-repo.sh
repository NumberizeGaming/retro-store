#!/bin/bash
# Create (or refresh) the reprepro configuration and publish an empty, signed
# release. Safe to run again: packages and keys are left alone.
#   init-repo.sh [release ...]        default: lucid
. "$(dirname "$(readlink -f "$0")")/lib.sh"
as_repo_user "$@"
[ $# -gt 0 ] || set -- lucid

mkdir -p "$REPO_BASE/conf/filters" "$WWW_DIR"
for f in distributions updates; do
    install -m 644 "$CODE_DIR/repo/conf/$f" "$REPO_BASE/conf/$f"
done
sed "s|/srv/retro-store|$RETRO_ROOT|" "$CODE_DIR/repo/conf/options" > "$REPO_BASE/conf/options"
for f in "$CODE_DIR"/repo/conf/filters/*.list; do
    [ -e "$REPO_BASE/conf/filters/${f##*/}" ] || install -m 644 "$f" "$REPO_BASE/conf/filters/"
done

"$CODE_DIR/scripts/gen-key.sh"

for release in "$@"; do
    say "Publishing $release"
    repo export "$release"
done

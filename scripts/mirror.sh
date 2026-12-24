#!/bin/bash
# Mirror the seed packages and their dependencies from Ubuntu's archive.
#   mirror.sh [--dry-run] [--no-recommends] [release]      default: lucid
#
# 10.04 has received no updates since April 2015, so this is something you run
# after editing a seed list, not a cron job.
. "$(dirname "$(readlink -f "$0")")/lib.sh"
as_repo_user "$@"

DRY=0; CLOSURE_ARGS=(); RELEASE=lucid
for arg in "$@"; do
    case "$arg" in
        --dry-run) DRY=1 ;;
        --no-recommends) CLOSURE_ARGS+=("$arg") ;;
        -*) die "unknown option $arg" ;;
        *) RELEASE="$arg" ;;
    esac
done
SEEDS="${RETRO_SEEDS:-$CODE_DIR/repo/seeds/$RELEASE.list}"
[ -r "$SEEDS" ] || die "no seed list at $SEEDS"

OUT="$REPO_BASE/conf/filters/$RELEASE.list"
[ "$DRY" = 1 ] && OUT="$(mktemp -d)/$RELEASE.list"
say "Working out dependencies for $RELEASE"
"$CODE_DIR/scripts/resolve-closure.py" "$RELEASE" --seeds "$SEEDS" --out "$OUT" "${CLOSURE_ARGS[@]}"
if [ "$DRY" = 1 ]; then
    echo "Dry run: nothing downloaded. Package list: $OUT"
    exit 0
fi

say "Downloading packages"
# --noskipold: re-evaluate even if upstream is unchanged, because the seed list
# may have changed since last time.
repo --noskipold update "$RELEASE"

say "Importing application names and icons"
"$CODE_DIR/scripts/import-app-data.py" --www "$WWW_DIR" --release "$RELEASE" \
    --out "$RETRO_ROOT/metadata/$RELEASE"

"$CODE_DIR/scripts/verify-repo.sh" "$RELEASE"

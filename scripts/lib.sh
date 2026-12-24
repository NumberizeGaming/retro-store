# Shared settings for the repository scripts. Sourced, never run directly.
set -euo pipefail

CODE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONFIG_FILE="${RETRO_CONFIG:-/etc/retro-store/config.env}"
if [ -r "$CONFIG_FILE" ]; then
    # shellcheck disable=SC1090
    . "$CONFIG_FILE"
fi

: "${RETRO_HOST:=retro.example.org}"
: "${RETRO_ROOT:=/srv/retro-store}"
: "${RETRO_REPO_USER:=retrorepo}"
: "${RETRO_KEY_NAME:=Retro Ubuntu Archive Signing Key}"
: "${RETRO_KEY_EMAIL:=archive@$RETRO_HOST}"

REPO_BASE="$RETRO_ROOT/repo"
WWW_DIR="$RETRO_ROOT/www/ubuntu"
KEY_FILE="$WWW_DIR/retro-archive-keyring.asc"
export GNUPGHOME="$RETRO_ROOT/gnupg"
umask 022

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

# The signing key and reprepro database belong to one unprivileged account.
# If root runs a script, switch to that account and start it again.
as_repo_user() {
    [ "$(id -un)" = "$RETRO_REPO_USER" ] && return 0
    [ "$(id -u)" = 0 ] || die "run this as root or as $RETRO_REPO_USER"
    exec runuser -u "$RETRO_REPO_USER" -- env HOME="$RETRO_ROOT" \
        RETRO_CONFIG="$CONFIG_FILE" "$(readlink -f "$0")" "$@"
}

repo() { reprepro -b "$REPO_BASE" "$@"; }

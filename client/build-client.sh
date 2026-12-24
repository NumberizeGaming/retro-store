#!/bin/bash
# Build retro-store-client_<version>_all.deb for this server, and publish it.
#   build-client.sh [--no-publish] [version]        default version: 1.0
#
# Runs on the repository server because the package carries this server's name
# and its public signing key.
. "$(dirname "$(readlink -f "$0")")/../scripts/lib.sh"
as_repo_user "$@"

PUBLISH=1; VERSION=1.0
for arg in "$@"; do
    case "$arg" in
        --no-publish) PUBLISH=0 ;;
        -*) die "unknown option $arg" ;;
        *) VERSION="$arg" ;;
    esac
done
# Releases this package may be installed on. The client is tested on lucid only.
RELEASES="${RETRO_CLIENT_RELEASES:-lucid}"
SRC="$CODE_DIR/client"
[ -r "$KEY_FILE" ] || die "no public key at $KEY_FILE, run init-repo.sh first"
FINGERPRINT="$(gpg --batch --with-colons --show-keys "$KEY_FILE" | awk -F: '$1=="fpr"{print $10; exit}')"

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
ROOT="$WORK/root"
mkdir -p "$ROOT/DEBIAN"
cp -r "$SRC/files/usr" "$ROOT/"
mkdir -p "$ROOT/usr/share/retro-store" "$ROOT/usr/share/pixmaps"
cp "$CODE_DIR/storefront/static/img/bag.png" "$ROOT/usr/share/pixmaps/retro-store.png"
cp "$KEY_FILE" "$ROOT/usr/share/retro-store/archive-key.asc"
echo "HOST=$RETRO_HOST" > "$ROOT/usr/share/retro-store/settings"

fill() { # template destination
    sed -e "s|@HOST@|$RETRO_HOST|g" -e "s|@VERSION@|$VERSION|g" -e "s|@FINGERPRINT@|$FINGERPRINT|g" \
        -e "s|@RELEASES@|$RELEASES|g" -e "s|@KEY_NAME@|$RETRO_KEY_NAME|g" \
        -e "s|@KEY_EMAIL@|$RETRO_KEY_EMAIL|g" -e "s|@SIZE@|${SIZE:-0}|g" "$1" > "$2"
}
fill "$SRC/files/usr/share/applications/retro-store.desktop.in" "$ROOT/usr/share/applications/retro-store.desktop"
rm "$ROOT/usr/share/applications/retro-store.desktop.in"
SIZE="$(du -sk "$ROOT/usr" | cut -f1)"
fill "$SRC/DEBIAN/control.in" "$ROOT/DEBIAN/control"
for script in preinst postinst prerm postrm; do
    fill "$SRC/DEBIAN/$script" "$ROOT/DEBIAN/$script"
done
find "$ROOT" -type d -exec chmod 755 {} +
find "$ROOT" -type f -exec chmod 644 {} +
chmod 755 "$ROOT"/DEBIAN/{preinst,postinst,prerm,postrm} "$ROOT"/usr/bin/* \
    "$ROOT"/usr/lib/retro-store/*

# -Zgzip: dpkg on 10.04 cannot unpack the zstd or xz that is the default today.
DEB="$WORK/retro-store-client_${VERSION}_all.deb"
dpkg-deb -Zgzip --root-owner-group --build "$ROOT" "$DEB"

if [ "$PUBLISH" = 1 ]; then
    for release in $RELEASES; do
        "$CODE_DIR/scripts/add-deb.sh" "$release" "$DEB"
    done
    echo "It is linked from http://$RETRO_HOST/lucid/setup"
else
    cp "$DEB" /tmp/ && echo "Built /tmp/${DEB##*/}"
fi

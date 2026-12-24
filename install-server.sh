#!/bin/bash
# Set up the whole server on Debian 12+ or Ubuntu 22.04+. Run as root.
# Safe to run again after changing the code or the configuration.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run this as root" >&2; exit 1; }
SRC="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
APP=/opt/retro-store; ETC=/etc/retro-store
say() { printf '\033[1m==> %s\033[0m\n' "$*"; }

if [ ! -e "$ETC/config.env" ]; then
    install -D -m 644 "$SRC/config.env.example" "$ETC/config.env"
    echo "Created $ETC/config.env. Set RETRO_HOST in it, then run this again."
    exit 0
fi
. "$ETC/config.env"
[ "$RETRO_ROOT" = /srv/retro-store ] ||
    echo "note: RETRO_ROOT is not the default; the nginx and systemd files are adjusted to match"

say "Installing packages"
. /etc/os-release
KEYRING=ubuntu-keyring; [ "$ID" = debian ] && KEYRING=ubuntu-archive-keyring
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q --no-install-recommends reprepro gnupg gpgv "$KEYRING" ca-certificates \
    nginx python3-flask python3-pil gunicorn librsvg2-bin binutils bzip2 xz-utils curl openssl

say "Accounts and directories"
id "$RETRO_REPO_USER" >/dev/null 2>&1 ||
    useradd --system --home-dir "$RETRO_ROOT" --shell /usr/sbin/nologin "$RETRO_REPO_USER"
id retrostore >/dev/null 2>&1 ||
    useradd --system --home-dir "$RETRO_ROOT/data" --shell /usr/sbin/nologin retrostore
install -d -m 755 "$RETRO_ROOT" "$RETRO_ROOT/acme" "$APP"
install -d -m 755 -o "$RETRO_REPO_USER" "$RETRO_ROOT"/{repo,www,www/ubuntu,metadata,media}
install -d -m 700 -o "$RETRO_REPO_USER" "$RETRO_ROOT/gnupg"
install -d -m 750 -o retrostore "$RETRO_ROOT/data"

say "Copying the application to $APP"
if [ "$SRC" != "$APP" ]; then
    cp -r "$SRC/repo" "$SRC/scripts" "$SRC/storefront" "$SRC/client" "$APP/"
fi
chmod +x "$APP"/scripts/*.py "$APP"/scripts/*.sh "$APP"/client/build-client.sh
if [ ! -e "$ETC/secret.env" ]; then
    (umask 077; echo "RETRO_SECRET=$(openssl rand -hex 32)" > "$ETC/secret.env")
fi

say "Repository"
"$APP/scripts/init-repo.sh" "$RETRO_DEFAULT_RELEASE"

say "Web server"
install -d -m 750 "$ETC/tls"
if [ ! -e "$ETC/tls/fullchain.pem" ]; then
    openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=$RETRO_HOST" \
        -keyout "$ETC/tls/privkey.pem" -out "$ETC/tls/fullchain.pem" 2>/dev/null
fi
place() { # template destination
    sed -e "s|retro\.example\.org|$RETRO_HOST|g" -e "s|/srv/retro-store|$RETRO_ROOT|g" "$1" > "$2"
}
install -d /etc/nginx/snippets
place "$SRC/nginx/retro-store-locations.conf" /etc/nginx/snippets/retro-store-locations.conf
place "$SRC/nginx/retro-store.conf" /etc/nginx/sites-available/retro-store
ln -sf ../sites-available/retro-store /etc/nginx/sites-enabled/retro-store
nginx -t

place "$SRC/systemd/retro-storefront.service" /etc/systemd/system/retro-storefront.service
if [ -d /run/systemd/system ]; then
    systemctl daemon-reload
    systemctl enable retro-storefront nginx
    systemctl restart retro-storefront
    systemctl reload-or-restart nginx
fi

say "Done: http://$RETRO_HOST/"
echo "Next: $APP/scripts/mirror.sh --dry-run $RETRO_DEFAULT_RELEASE   (shows the download size)"

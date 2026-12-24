#!/bin/bash
# Create the repository signing key, in a form GnuPG 1.4 (2009) can verify.
#
# What Ubuntu 10.04's gnupg 1.4.10 does and does not understand:
#
#   Ed25519 / ECDSA keys   no   added in GnuPG 2.1 (2014). This is the default
#                               key type in modern gpg, so it must be overridden.
#   RSA up to 4096 bits    yes
#   v5/v6 key formats      no   RSA keys made here are always v4
#   SHA-256 signatures     yes  so SHA-1 is not needed, and is not used
#   SHA-512 signatures     yes  modern gpg's default; pinned to SHA-256 anyway
#   Signing subkeys        yes  not used: one primary key is easier to audit
#
# The key has no passphrase because reprepro signs unattended, and no expiry
# because clients have no way of fetching a renewed copy. Protect the directory.
. "$(dirname "$(readlink -f "$0")")/lib.sh"
as_repo_user "$@"

mkdir -p "$GNUPGHOME" "$WWW_DIR"
chmod 700 "$GNUPGHOME"

cat > "$GNUPGHOME/gpg.conf" <<'CONF'
digest-algo SHA256
cert-digest-algo SHA256
personal-digest-preferences SHA256 SHA512 SHA1
default-preference-list SHA256 SHA512 SHA1 AES256 AES CAST5 3DES ZLIB BZIP2 ZIP Uncompressed
no-emit-version
CONF

fingerprint() {
    gpg --batch --with-colons --list-secret-keys "=$RETRO_KEY_NAME <$RETRO_KEY_EMAIL>" 2>/dev/null |
        awk -F: '$1=="fpr"{print $10; exit}' || true
}

FPR="$(fingerprint)"
if [ -z "$FPR" ]; then
    say "Generating a 4096-bit RSA signing key"
    gpg --batch --generate-key <<PARAMS
%no-protection
Key-Type: RSA
Key-Length: 4096
Key-Usage: cert,sign
Name-Real: $RETRO_KEY_NAME
Name-Email: $RETRO_KEY_EMAIL
Expire-Date: 0
%commit
PARAMS
    FPR="$(fingerprint)"
    [ -n "$FPR" ] || die "key generation failed"
else
    say "Signing key already exists, keeping it"
fi

# "SignWith: yes" in conf/distributions uses gpg's default key. Pin it.
echo "default-key $FPR" >> "$GNUPGHOME/gpg.conf"

# reprepro checks upstream Release files against these public keys.
UBUNTU_KEYS=()
for ring in /usr/share/keyrings/ubuntu-archive-removed-keys.gpg \
            /usr/share/keyrings/ubuntu-archive-keyring.gpg; do
    [ -r "$ring" ] && UBUNTU_KEYS+=("$ring")
done
[ "${#UBUNTU_KEYS[@]}" -gt 0 ] ||
    die "no Ubuntu archive keyring found (install ubuntu-keyring, or ubuntu-archive-keyring on Debian)"
for id in 630239CC130E1A7FD81A27B140976EAF437D05B5 \
          790BC7277767219C42C86F933B4FE6ACC0B21F32; do
    for ring in "${UBUNTU_KEYS[@]}"; do
        gpg --batch --quiet --no-default-keyring --keyring "$ring" --export "$id" 2>/dev/null
    done | gpg --batch --quiet --import
    gpg --batch --list-keys "$id" >/dev/null 2>&1 || die "Ubuntu archive key $id is missing"
done

# ASCII armour, because that is what "apt-key add" on 10.04 is usually fed.
gpg --batch --yes --armor --export-options export-minimal --output "$KEY_FILE" --export "$FPR"
chmod 644 "$KEY_FILE"

say "Public key: $KEY_FILE"
gpg --batch --fingerprint "$FPR"
echo "Back up $GNUPGHOME offline. If it is lost, every client must be re-keyed by hand."

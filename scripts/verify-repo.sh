#!/bin/bash
# Check a published release the way a 2010 client will see it.
#   verify-repo.sh [release] [http://host/ubuntu]
. "$(dirname "$(readlink -f "$0")")/lib.sh"
as_repo_user "$@"
RELEASE="${1:-lucid}"; URL="${2:-}"
DIST="$WWW_DIR/dists/$RELEASE"
FAILED=0
ok()  { echo "  ok    $*"; }
bad() { echo "  FAIL  $*"; FAILED=1; }
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT

say "Signature on $RELEASE"
gpg --batch --dearmor < "$KEY_FILE" > "$WORK/key.gpg"
gpgv --keyring "$WORK/key.gpg" "$DIST/Release.gpg" "$DIST/Release" 2>/dev/null &&
    ok "Release.gpg verifies with the published key" || bad "Release.gpg does not verify"
PACKET="$(gpg --batch --list-packets "$DIST/Release.gpg" 2>/dev/null)"
grep -q 'algo 1,' <<<"$PACKET" && ok "RSA key" || bad "not an RSA key: 10.04 cannot use it"
grep -Eq 'digest algo (8|10),' <<<"$PACKET" && ok "SHA-2 digest" || bad "unexpected digest algorithm"
grep -q '^:signature packet:.*' <<<"$PACKET" && grep -q 'version 4' <<<"$PACKET" &&
    ok "OpenPGP v4 signature" || bad "not a v4 signature"

say "Release file"
for section in MD5Sum SHA1 SHA256; do
    grep -q "^$section:" "$DIST/Release" && ok "$section hashes present" || bad "$section missing"
done
grep -q '^Valid-Until' "$DIST/Release" && bad "Valid-Until breaks machines with a wrong clock" ||
    ok "no Valid-Until"
grep -Eq '\.(xz|zst)$' "$DIST/Release" && bad ".xz/.zst indexes are listed" || ok "only gz/bz2 indexes"

say "Index checksums"
awk '/^SHA256:/{on=1;next} /^[^ ]/{on=0} on{print $1"  "$3}' "$DIST/Release" > "$WORK/sums"
# reprepro lists the uncompressed files too but only stores what DebIndices asks for.
(cd "$DIST" && sha256sum --quiet --ignore-missing -c "$WORK/sums") &&
    ok "$(wc -l < "$WORK/sums") entries match" || bad "index checksum mismatch"

say "Package pool"
repo check "$RELEASE" >/dev/null && repo --silent checkpool fast >/dev/null &&
    ok "every listed package is present" || bad "reprepro check failed"

if [ -n "$URL" ]; then
    say "Over the network: $URL"
    [ "$(curl -s -o /dev/null -w '%{http_code}' "$URL/dists/$RELEASE/Release")" = 200 ] &&
        ok "Release is served with no redirect" || bad "Release was not a plain 200"
    curl -sI -H 'Accept-Encoding: gzip' "$URL/dists/$RELEASE/main/binary-i386/Packages.gz" |
        grep -qi '^content-encoding' && bad "Packages.gz gets a Content-Encoding header" ||
        ok "Packages.gz is served as is"
fi
[ "$FAILED" = 0 ] && say "All checks passed" || die "some checks failed"

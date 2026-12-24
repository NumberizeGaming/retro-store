#!/bin/bash
# Build a package inside the Ubuntu 10.04 container.
#   build-package.sh <recipe> [i386 | amd64 ...]      default: all it supports
#
# Runs on any machine with Docker. The finished .deb files land in build/out.
#
# What happens, in order:
#   1. Sources are downloaded HERE and checked against the recipe's SHA-256.
#      The container could not do it: OpenSSL from 2010 cannot open a modern
#      HTTPS site. It gets no network at all, so a build cannot fetch anything
#      that was not checked.
#   2. The recipe's build.sh compiles and packages inside Lucid.
#   3. scripts/check-deb.py confirms that Lucid's dpkg can unpack the result
#      and that no binary needs a newer glibc.
#   4. The program is started once, as a smoke test.
#
# Files go in and out as tar streams instead of mounted folders, so this works
# the same with Docker on Linux, WSL and Git Bash, and never leaves root-owned
# files behind.
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1   # stops Git Bash on Windows from rewriting /work

say() { printf '\033[1m==> %s\033[0m\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }
[ $# -ge 1 ] || die "usage: build-package.sh <recipe> [i386|amd64|all ...]; recipes: $(ls recipes | xargs)"

RECIPE="$1"; shift
[ -f "recipes/$RECIPE/recipe.sh" ] || die "no recipe called $RECIPE"
SOURCES=""; SMOKE=""; BUILD_DEPS=""
. "recipes/$RECIPE/recipe.sh"      # sets NAME, VERSION, ARCHES and maybe the others
[ $# -gt 0 ] || set -- $ARCHES
JOBS="${JOBS:-$(nproc 2>/dev/null || echo 2)}"

say "Preparing the Lucid build image (the first time takes a few minutes)"
docker build --quiet --target tools -t retro-lucid-tools - < Dockerfile >/dev/null
docker build --quiet --target lucid -t retro-lucid-build - < Dockerfile >/dev/null
BUILDER=retro-lucid-build
if [ -n "$BUILD_DEPS" ]; then
    say "Adding Lucid's $BUILD_DEPS"
    BUILDER="retro-lucid-build-$RECIPE"
    docker build --quiet -t "$BUILDER" - >/dev/null <<DOCKERFILE
FROM retro-lucid-build
RUN apt-get update && apt-get -y install --no-install-recommends $BUILD_DEPS && apt-get clean
DOCKERFILE
fi

mkdir -p cache out
STAGE="$(mktemp -d)"; trap 'rm -rf "$STAGE"' EXIT
mkdir "$STAGE/src" "$STAGE/recipe"
cp -r "recipes/$RECIPE/." "$STAGE/recipe/"
cp lib.sh "$STAGE/"
cp ../scripts/check-deb.py "$STAGE/"
while read -r url sum; do
    [ -n "$url" ] || continue
    file="cache/${url##*/}"
    if ! [ -f "$file" ]; then
        say "Downloading ${url##*/}"
        curl -fL --retry 3 -sS -o "$file.part" "$url"
        mv "$file.part" "$file"
    fi
    echo "$sum  $file" | sha256sum -c --quiet - || die "$file does not match its checksum; delete it and try again"
    cp "$file" "$STAGE/src/"
done <<< "$SOURCES"

for ARCH in "$@"; do
    case " $ARCHES " in *" $ARCH "*) ;; *) die "$RECIPE cannot be built for $ARCH" ;; esac
    say "Building $NAME $VERSION for $ARCH inside Ubuntu 10.04"
    DEB="${NAME}_${VERSION}_${ARCH}.deb"
    # Progress goes to stderr; stdout carries the finished package.
    tar -C "$STAGE" -cf - src recipe lib.sh |
        docker run --rm -i --network none -e JOBS="$JOBS" \
            -e NAME="$NAME" -e VERSION="$VERSION" -e ARCH="$ARCH" "$BUILDER" \
            bash -c 'tar -xf - && { bash -e recipe/build.sh >&2 </dev/null; } && tar -C out -cf - .' \
            > "$STAGE/out.tar" || die "the build of $NAME for $ARCH failed, see the messages above"
    tar -C out -xf "$STAGE/out.tar"
    [ -f "out/$DEB" ] || die "build.sh did not end with make_deb, so there is no $DEB"

    say "Checking $DEB"
    tar -cf - -C "$STAGE" check-deb.py -C "$PWD/out" "$DEB" |
        docker run --rm -i --network none retro-lucid-tools \
            sh -c 'cd /tmp && tar -xf - && python3 check-deb.py lucid *.deb'

    if [ -n "$SMOKE" ]; then
        # 64-bit programs are started on a current Ubuntu, because the Lucid
        # image is 32-bit (see the Dockerfile). That still proves they work;
        # the check above is what proves they fit Lucid.
        IMAGE=retro-lucid-build; [ "$ARCH" = amd64 ] && IMAGE=retro-lucid-tools
        tar -C out -cf - "$DEB" | docker run --rm -i --network none "$IMAGE" \
            sh -c "cd /tmp && tar -xf - && dpkg-deb -x *.deb root && root/$SMOKE"
    fi
done
say "Done. Publish with: scripts/add-deb.sh lucid build/out/${NAME}_${VERSION}_*.deb"

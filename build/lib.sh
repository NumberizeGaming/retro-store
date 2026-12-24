# Helpers for build.sh scripts. Runs inside the Ubuntu 10.04 container, so this
# is the bash, coreutils and dpkg of 2010.
#
# Set by build-package.sh: NAME VERSION ARCH JOBS
set -e
WORK=/work
SRC="$WORK/src"
RECIPE="$WORK/recipe"
ROOT="$WORK/root"          # what will be installed; build.sh fills this
OUT="$WORK/out"
mkdir -p "$ROOT/DEBIAN" "$OUT"

# Lucid's GCC makes programs for both architectures.
case "$ARCH" in
    amd64) export CC="gcc -m64" CXX="g++ -m64"; TRIPLET=x86_64-linux-gnu ;;
    i386)  export CC="gcc -m32" CXX="g++ -m32"; TRIPLET=i486-linux-gnu ;;
    all)   TRIPLET= ;;
esac

# Turn $ROOT into a .deb. $RECIPE/control holds the fields that never change;
# Version, Architecture and Installed-Size are added here.
make_deb() {
    find "$ROOT" -type f -not -path '*/DEBIAN/*' | while read -r f; do
        if file -b "$f" | grep -q '^ELF.*not stripped'; then strip --strip-unneeded "$f"; fi
    done
    local size
    size="$(du -sk --exclude=DEBIAN "$ROOT" | cut -f1)"
    {
        echo "Package: $NAME"
        echo "Version: $VERSION"
        echo "Architecture: $ARCH"
        echo "Installed-Size: $size"
        cat "$RECIPE/control"
    } > "$ROOT/DEBIAN/control"
    for script in preinst postinst prerm postrm; do
        if [ -f "$RECIPE/$script" ]; then
            install -m 755 "$RECIPE/$script" "$ROOT/DEBIAN/$script"
        fi
    done
    (cd "$ROOT" && find . -type f -not -path './DEBIAN/*' -printf '%P\0' | sort -z |
        xargs -0 md5sum > DEBIAN/md5sums)
    chmod 644 "$ROOT/DEBIAN/control" "$ROOT/DEBIAN/md5sums"
    find "$ROOT" -type d -exec chmod 755 {} +
    chown -R root:root "$ROOT"
    # This dpkg-deb is Lucid's own, so the result is a format Lucid can read.
    dpkg-deb --build "$ROOT" "$OUT/${NAME}_${VERSION}_${ARCH}.deb"
}

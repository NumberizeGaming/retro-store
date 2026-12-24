# Runs inside Ubuntu 10.04. Current OpenSSL is linked into curl statically, so
# the package needs nothing from the system except glibc.
. /work/lib.sh
PREFIX="$WORK/openssl"

echo "--- compiler: $($CC --version | head -1), glibc $(getconf GNU_LIBC_VERSION)"

# --- OpenSSL: static libraries only -------------------------------------------
cd "$WORK"
tar -xzf "$SRC"/openssl-*.tar.gz
cd openssl-*/
case "$ARCH" in
    i386)  TARGET=linux-x86 ;;
    amd64) TARGET=linux-x86_64 ;;
esac
CC=gcc ./Configure "$TARGET" --prefix="$PREFIX" --libdir=lib --openssldir=/etc/ssl \
    no-shared no-module no-tests no-apps no-docs no-legacy no-dso no-async no-afalgeng
make -s -j"$JOBS" build_libs
make -s install_dev

# --- curl ---------------------------------------------------------------------
cd "$WORK"
tar -xzf "$SRC"/curl-*.tar.gz
cd curl-*/
./configure --quiet --host="$TRIPLET" --prefix=/usr \
    --disable-shared --enable-static --disable-dependency-tracking \
    --with-openssl="$PREFIX" \
    --with-ca-bundle=/usr/share/retro-certificates/ca-bundle.crt \
    --without-zlib --without-brotli --without-zstd --without-libpsl --without-libidn2 \
    --without-nghttp2 --disable-ldap --disable-ldaps --disable-manual \
    --disable-docs LIBS="-lpthread -ldl"
make -s -j"$JOBS"

# --- package ------------------------------------------------------------------
DOC="$ROOT/usr/share/doc/$NAME"
install -D -m 755 src/curl "$ROOT/usr/bin/retro-curl"
mkdir -p "$DOC"
{
    echo "retro-curl is curl, statically linked with OpenSSL."
    echo "Sources: https://curl.se/ and https://openssl-library.org/"
    printf '\n===== curl =====\n\n'
    cat COPYING
    printf '\n===== OpenSSL =====\n\n'
    cat "$WORK"/openssl-*/LICENSE.txt
} > "$DOC/copyright"
chmod 644 "$DOC/copyright"
make_deb

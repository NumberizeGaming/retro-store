# Runs inside Ubuntu 10.04. $CC is its compiler, set up for the right architecture.
. /work/lib.sh
tar -xzf "$SRC"/zstd-*.tar.gz
cd zstd-*/

# Before glibc 2.17, clock_gettime() was in a library of its own, librt.
export LDFLAGS="-lrt"
# Without the optional libraries, so that the package needs only glibc.
make -C programs zstd-release -j"$JOBS" HAVE_ZLIB=0 HAVE_LZMA=0 HAVE_LZ4=0

install -D -m 755 programs/zstd "$ROOT/usr/bin/zstd"
ln -s zstd "$ROOT/usr/bin/unzstd"
ln -s zstd "$ROOT/usr/bin/zstdcat"
install -D -m 644 programs/zstd.1 "$ROOT/usr/share/man/man1/zstd.1"
gzip -9n "$ROOT/usr/share/man/man1/zstd.1"
install -D -m 644 LICENSE "$ROOT/usr/share/doc/$NAME/copyright"
make_deb

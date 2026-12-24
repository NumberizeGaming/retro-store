NAME=retro-curl
VERSION=8.24.0-1~lucid1
ARCHES="i386 amd64"
SMOKE="usr/bin/retro-curl --version"
# curl's checksum was taken from a file whose PGP signature by Daniel Stenberg
# (27ED EAF2 2F3A BCEB 50DB 9A12 5CC9 08FD B71E 12C2) was verified first.
# OpenSSL publishes this checksum next to its release.
SOURCES="
https://curl.se/download/curl-8.24.0.tar.gz 879678355aba249bff88332d297dae28c606dbd435720faa52d166c2abf15ef4
https://github.com/openssl/openssl/releases/download/openssl-3.5.10/openssl-3.5.10.tar.gz 809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03
"

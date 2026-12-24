NAME=ca-certificates-retro
VERSION=20261203-1~lucid1
ARCHES="all"
BUILD_DEPS="openssl"        # Lucid packages the build itself needs
# Mozilla's root certificates, as extracted by the curl project. To update, take
# a newer dated file and its checksum from https://curl.se/docs/caextract.html
SOURCES="
https://curl.se/ca/cacert-2026-12-03.pem e356a5219f234da64b8589947e3a6f1ed9fc0906358c8d354d804bf3c0ff2f12
"

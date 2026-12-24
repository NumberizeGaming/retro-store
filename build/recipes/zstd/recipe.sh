# The simplest recipe here: start from this one for your own packages.
NAME=zstd
VERSION=1.5.7-1~lucid1
ARCHES="i386 amd64"
SMOKE="usr/bin/zstd --version"     # a command that must succeed afterwards
# The address and SHA-256 of everything the build needs, one per line.
SOURCES="
https://github.com/facebook/zstd/releases/download/v1.5.7/zstd-1.5.7.tar.gz eb33e51f49a15e023950cd7825ca74a4a2b43db8354825ac24fc1b7ee09e6fa3
"

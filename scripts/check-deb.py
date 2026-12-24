#!/usr/bin/env python3
"""Refuse a .deb that an old Ubuntu release could not install or run.

A package built on a modern machine usually fails on 10.04 in one of two ways:
dpkg cannot unpack it (xz or zstd members), or it unpacks and then dies with
"version `GLIBC_2.xx' not found". Both can be read from the file up front.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

GZ, OLD = {".gz"}, {"", ".gz", ".bz2", ".lzma"}
LIMITS = {
    # release: control member, data member, then newest symbol versions shipped
    "hardy":   dict(control=GZ, data=OLD, GLIBC="2.7", GLIBCXX="3.4.9", CXXABI="1.3.2", GCC="4.2.0"),
    "lucid":   dict(control=GZ, data=OLD, GLIBC="2.11", GLIBCXX="3.4.13", CXXABI="1.3.3", GCC="4.4.0"),
    "precise": dict(control=GZ, data=OLD | {".xz"}, GLIBC="2.15", GLIBCXX="3.4.16", CXXABI="1.3.6", GCC="4.6.0"),
    "trusty":  dict(control=GZ, data=OLD | {".xz"}, GLIBC="2.19", GLIBCXX="3.4.19", CXXABI="1.3.7", GCC="4.8.0"),
}
REQUIRED = ("Package", "Version", "Architecture", "Maintainer", "Section", "Priority", "Description")


def number(version):
    return tuple(int(part) for part in version.split("."))


def ar_members(path):
    with open(path, "rb") as handle:
        if handle.read(8) != b"!<arch>\n":
            raise ValueError("not a .deb (missing ar header)")
        while len(header := handle.read(60)) == 60:
            yield header[:16].decode("ascii", "replace").strip().rstrip("/")
            size = int(header[48:58])
            handle.seek(size + size % 2, 1)


def check(path, release):
    limits, problems = LIMITS[release], []
    for member in ar_members(path):
        for kind in ("control", "data"):
            if member.startswith(kind + ".tar"):
                suffix = member[len(kind + ".tar"):]
                if suffix not in limits[kind]:
                    problems.append(f"{member}: dpkg in {release} cannot read this. "
                                    "Rebuild with: dpkg-deb -Zgzip --build ...")

    def field(name):
        return subprocess.run(["dpkg-deb", "-f", str(path), name],
                              check=True, capture_output=True, text=True).stdout.strip()

    for name in REQUIRED:
        if not field(name):
            problems.append(f"control file has no {name} field")
    if field("Architecture") not in ("i386", "amd64", "all"):
        problems.append(f"architecture '{field('Architecture')}' is not carried by this repository")

    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["dpkg-deb", "-x", str(path), scratch], check=True)
        for file in Path(scratch).rglob("*"):
            if file.is_symlink() or not file.is_file():
                continue
            with open(file, "rb") as handle:
                if handle.read(4) != b"\x7fELF":
                    continue
            where = "/" + str(file.relative_to(scratch))
            if field("Architecture") == "all":
                problems.append(f"{where}: compiled binary in an Architecture: all package")
            dump = subprocess.run(["objdump", "-p", str(file)], capture_output=True, text=True).stdout
            needs = dump.partition("Version References:")[2]
            for family, version in sorted(set(re.findall(r"\b(GLIBC|GLIBCXX|CXXABI|GCC)_(\d[\d.]*)", needs))):
                if number(version) > number(limits[family]):
                    problems.append(f"{where}: needs {family}_{version}, but {release} "
                                    f"stops at {family}_{limits[family]}. Build it inside {release}.")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("release", choices=sorted(LIMITS))
    parser.add_argument("deb", nargs="+", type=Path)
    args = parser.parse_args()
    failed = False
    for deb in args.deb:
        try:
            problems = check(deb, args.release)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            problems = [str(error)]
        print(f"{'REJECTED' if problems else 'ok'}  {deb.name}")
        for problem in problems:
            print(f"    - {problem}")
        failed |= bool(problems)
    sys.exit(failed)


if __name__ == "__main__":
    main()

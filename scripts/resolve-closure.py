#!/usr/bin/env python3
"""Turn a short seed list into a reprepro FilterList with every dependency.

A partial mirror is only useful if apt can satisfy everything from it, so this
walks Depends, Pre-Depends and (for the seeds themselves) Recommends through
the upstream indexes. It only picks names: reprepro still verifies signatures
and checksums when it downloads the packages.
"""
import argparse
import gzip
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storefront"))
from retrostore.debian import parse_stanzas, version_key  # noqa: E402

UPSTREAM = {
    "trusty": "https://archive.ubuntu.com/ubuntu",
}
DEFAULT_UPSTREAM = "https://old-releases.ubuntu.com/ubuntu"
PRIORITY = {"required": 0, "important": 1, "standard": 2, "optional": 3, "extra": 4}


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "retro-store-mirror"})
    with urllib.request.urlopen(request, timeout=120) as response:
        return gzip.decompress(response.read()).decode("utf-8", "replace")


def load_index(base, release, arch, components):
    """Newest version of every package across release, -updates and -security."""
    urls = [
        f"{base}/dists/{release}{pocket}/{component}/binary-{arch}/Packages.gz"
        for pocket in ("", "-updates", "-security")
        for component in components
    ]
    packages = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        for text in pool.map(fetch, urls):
            for stanza in parse_stanzas(text):
                old = packages.get(stanza["Package"])
                if old is None or version_key(stanza["Version"]) > version_key(old["Version"]):
                    packages[stanza["Package"]] = stanza
    return packages


def groups(field):
    """'a (>= 1), b | c' -> [['a'], ['b', 'c']]"""
    for group in filter(None, (g.strip() for g in field.split(","))):
        yield [re.split(r"[\s(\[:]", alt.strip(), maxsplit=1)[0] for alt in group.split("|")]


def closure(packages, seeds, recommends):
    providers = {}
    for name, stanza in packages.items():
        for (virtual,) in groups(stanza.get("Provides", "")):
            providers.setdefault(virtual, []).append(name)
    for names in providers.values():
        names.sort(key=lambda n: (PRIORITY.get(packages[n].get("Priority"), 5), len(n), n))

    chosen, missing = set(), set()
    queue = [s for s in seeds if s in packages]
    while queue:
        name = queue.pop()
        if name in chosen:
            continue
        chosen.add(name)
        stanza = packages[name]
        wanted = list(groups(stanza.get("Pre-Depends", ""))) + list(groups(stanza.get("Depends", "")))
        optional = list(groups(stanza.get("Recommends", ""))) if recommends and name in seeds else []
        for group in wanted + optional:
            if any(alt in chosen or chosen.intersection(providers.get(alt, ())) for alt in group):
                continue
            pick = next((alt for alt in group if alt in packages), None)
            if pick is None:
                pick = next((providers[alt][0] for alt in group if alt in providers), None)
            if pick:
                queue.append(pick)
            elif group in wanted:
                missing.add(f"{name} needs {' | '.join(group)}")
    return chosen, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("release")
    parser.add_argument("--seeds", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--arch", action="append", help="default: i386 and amd64")
    parser.add_argument("--no-recommends", action="store_true")
    args = parser.parse_args()

    seeds = {
        line.split("#")[0].strip() for line in args.seeds.read_text(encoding="utf-8").splitlines()
    } - {""}
    base = UPSTREAM.get(args.release, DEFAULT_UPSTREAM)
    names, files, known = set(), {}, set()
    for arch in args.arch or ["i386", "amd64"]:
        packages = load_index(base, args.release, arch, ("main", "universe"))
        chosen, missing = closure(packages, seeds, not args.no_recommends)
        known |= seeds & packages.keys()
        names |= chosen
        for name in chosen:
            files[packages[name]["Filename"]] = int(packages[name]["Size"])
        for problem in sorted(missing):
            print(f"warning ({arch}): {problem}", file=sys.stderr)
    for seed in sorted(seeds - known):
        print(f"warning: seed '{seed}' does not exist in {args.release} main/universe", file=sys.stderr)
    if not names:
        sys.exit("error: nothing to mirror, check the seed list")

    # Written then renamed, so an interrupted run never leaves a short list.
    temporary = args.out.with_suffix(".tmp")
    temporary.write_text(
        "".join(f"{name}\tinstall\n" for name in sorted(names)), encoding="utf-8", newline="\n"
    )
    os.replace(temporary, args.out)
    print(f"{len(known)} seeds -> {len(names)} packages, "
          f"{len(files)} files, {sum(files.values()) / 1e6:.0f} MB to mirror")


if __name__ == "__main__":
    main()

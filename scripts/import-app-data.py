#!/usr/bin/env python3
"""Reuse the original Software Center's app names, categories and icons.

Ubuntu shipped them in the app-install-data package. If that package has been
mirrored, unpack it and write:

    <out>/app-install.json     names, summaries, categories, popularity
    <out>/../../media/icons/   one 48x48 PNG per mirrored package

Icons are converted because Firefox 3.6 cannot show SVG or XPM in an <img>.
"""
import argparse
import configparser
import gzip
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageColor

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storefront"))
from retrostore.debian import parse_stanzas  # noqa: E402

# Checked in order: first match wins, so narrow categories come first.
CATEGORY_MAP = [
    ("Game", "games"), ("Education", "education"), ("Science", "education"),
    ("Development", "programming"), ("Graphics", "graphics"), ("AudioVideo", "sound-video"),
    ("Audio", "sound-video"), ("Video", "sound-video"), ("Network", "internet"),
    ("Office", "office"), ("System", "system"), ("Settings", "system"), ("Utility", "accessories"),
]
SIZE = 48


def mirrored_packages(www, release):
    """{package: path of its .deb} for everything published in this release."""
    found = {}
    for index in sorted((www / "dists" / release).glob("*/binary-*/Packages.gz")):
        for stanza in parse_stanzas(gzip.decompress(index.read_bytes()).decode("utf-8", "replace")):
            found[stanza["Package"]] = www / stanza["Filename"]
    return found


def read_entries(folder):
    by_package = {}
    for path in sorted(folder.glob("*.desktop")):
        parser = configparser.RawConfigParser(strict=False, delimiters=("=",), comment_prefixes=("#",))
        parser.optionxform = str
        try:
            parser.read_string(path.read_text(encoding="utf-8", errors="replace"))
            entry = dict(parser["Desktop Entry"])
        except (configparser.Error, KeyError):
            continue
        if entry.get("X-AppInstall-Package") and entry.get("Name"):
            by_package.setdefault(entry["X-AppInstall-Package"], []).append((path.stem, entry))
    return by_package


def choose(package, entries):
    """A package can hold several apps. Return its main entry and whether it is clear-cut."""
    for stem, entry in entries:
        if stem == package:
            return entry, True
    entries = sorted(entries, key=lambda e: -int(e[1].get("X-AppInstall-Popcon") or 0))
    return entries[0][1], len(entries) == 1


def read_xpm(path):
    """Pillow only reads XPMs with one character per pixel; most here have two."""
    rows = re.findall(r'"((?:[^"\\]|\\.)*)"', path.read_text(encoding="latin-1"))
    width, height, colours, chars = map(int, rows[0].split()[:4])
    palette = {}
    for row in rows[1:colours + 1]:
        words = row[chars:].split()
        value = words[words.index("c") + 1] if "c" in words else "None"
        if value.lower() == "none":
            palette[row[:chars]] = (0, 0, 0, 0)
            continue
        if re.fullmatch(r"#[0-9A-Fa-f]{12}", value):  # 16 bits per channel
            value = "#" + value[1:3] + value[5:7] + value[9:11]
        try:
            palette[row[:chars]] = ImageColor.getrgb(value)[:3] + (255,)
        except ValueError:  # an X11 colour name that CSS does not have
            palette[row[:chars]] = (128, 128, 128, 255)
    pixels = [palette[row[x * chars:(x + 1) * chars]]
              for row in rows[colours + 1:colours + 1 + height] for x in range(width)]
    image = Image.new("RGBA", (width, height))
    image.putdata(pixels)
    return image


def convert_icon(source, target):
    with tempfile.NamedTemporaryFile(suffix=".png") as rendered:
        if source.suffix == ".svg":
            subprocess.run(["rsvg-convert", "-w", str(SIZE), "-h", str(SIZE), "-a", "-o", rendered.name,
                            str(source)], check=True, capture_output=True)
            source = Path(rendered.name)
        with read_xpm(source) if source.suffix == ".xpm" else Image.open(source) as image:
            image = image.convert("RGBA")
            image.thumbnail((SIZE, SIZE), Image.LANCZOS)
            canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
            canvas.paste(image, ((SIZE - image.width) // 2, (SIZE - image.height) // 2))
            canvas.save(target, optimize=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--www", required=True, type=Path)
    parser.add_argument("--release", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    mirrored = mirrored_packages(args.www, args.release)
    deb = mirrored.get("app-install-data")
    if deb is None:
        print("app-install-data is not mirrored; the store will use package names instead")
        return
    icon_dir = args.out.parent.parent / "media" / "icons"
    icon_dir.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)

    result, icons, skipped = {}, 0, 0
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["dpkg-deb", "-x", str(deb), scratch], check=True)
        data = Path(scratch) / "usr/share/app-install"
        files = {}
        for path in sorted((data / "icons").iterdir()):
            files[path.name] = path
            files.setdefault(path.stem, path)
        for package, entries in read_entries(data / "desktop").items():
            entry, clear = choose(package, entries)
            tags = set(entry.get("Categories", "").split(";"))
            record = {"popularity": int(entry.get("X-AppInstall-Popcon") or 0)}
            if clear:
                record["name"] = entry["Name"].strip()
                if entry.get("Comment", "").strip():
                    record["summary"] = entry["Comment"].strip()
            category = next((slug for tag, slug in CATEGORY_MAP if tag in tags), None)
            if category:
                record["category"] = category
            result[package] = record

            icon = files.get(Path(entry.get("Icon", "")).name)
            if icon and package in mirrored:
                try:
                    convert_icon(icon, icon_dir / f"{package}.png")
                    icons += 1
                except (OSError, ValueError, LookupError, SyntaxError, subprocess.CalledProcessError):
                    skipped += 1

    temporary = args.out / "app-install.tmp"
    temporary.write_text(json.dumps(result, indent=1, sort_keys=True, ensure_ascii=False),
                         encoding="utf-8")
    os.replace(temporary, args.out / "app-install.json")
    print(f"{len(result)} apps described, {icons} icons converted, {skipped} unreadable icons skipped")


if __name__ == "__main__":
    main()

"""The app catalogue: read straight from the published repository.

There is no package database to keep in sync. The catalogue is built from
dists/<release>/**/Packages.gz and rebuilt when the Release file changes, so
whatever reprepro publishes is what the store shows.
"""
import gzip
import hashlib
import json
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from .debian import NAME_RE, description_blocks, parse_stanzas, version_key

log = logging.getLogger(__name__)

RELEASES = {
    "hardy": ("8.04 LTS", "Hardy Heron"),
    "lucid": ("10.04 LTS", "Lucid Lynx"),
    "precise": ("12.04 LTS", "Precise Pangolin"),
    "trusty": ("14.04 LTS", "Trusty Tahr"),
}

CATEGORIES = {
    "retro-patches": "Retro Patches",
    "accessories": "Accessories",
    "education": "Education",
    "games": "Games",
    "graphics": "Graphics",
    "internet": "Internet",
    "office": "Office",
    "programming": "Programming",
    "sound-video": "Sound & Video",
    "system": "System",
}

SECTION_CATEGORY = {
    "comm": "internet", "mail": "internet", "net": "internet", "news": "internet", "web": "internet",
    "games": "games", "graphics": "graphics", "sound": "sound-video", "video": "sound-video",
    "editors": "office", "tex": "office", "text": "office",
    "database": "programming", "devel": "programming", "interpreters": "programming",
    "java": "programming", "vcs": "programming",
    "education": "education", "electronics": "education", "math": "education", "science": "education",
    "admin": "system", "base": "system", "kernel": "system", "otherosfs": "system", "shells": "system",
}

# Hidden behind "Show technical items", as the original Software Center did.
TECHNICAL_SECTIONS = {
    "cli-mono", "debug", "doc", "fonts", "gnu-r", "haskell", "introspection", "libdevel", "libs",
    "localization", "metapackages", "ocaml", "oldlibs", "perl", "php", "python", "ruby",
    "translations", "zope",
}
TECHNICAL_NAME = re.compile(r"(-(common|data|dbg|dev|doc|bin|base|core|locales?)|^lib.+\d)\Z")
RETRO = "retro-extras"


@dataclass
class App:
    package: str
    stanza: dict
    component: str
    builds: dict = field(default_factory=dict)  # architecture -> stanza
    name: str = ""
    summary: str = ""
    category: str = "accessories"
    technical: bool = False
    icon: str = ""
    screenshots: list = field(default_factory=list)
    popularity: int = 0
    note: str = ""

    @property
    def version(self):
        return self.stanza["Version"]

    @property
    def is_retro(self):
        return self.component == RETRO

    @property
    def homepage(self):
        url = self.stanza.get("Homepage", "")
        return url if url.startswith(("http://", "https://")) else ""

    @property
    def description(self):
        return description_blocks(self.stanza.get("Description", "").partition("\n")[2])

    @property
    def maintainer(self):
        # Shown publicly, so without the e-mail address.
        return re.sub(r"\s*<.*?>", "", self.stanza.get("Maintainer", ""))

    @property
    def search_text(self):
        return f"{self.package} {self.name} {self.summary}".lower()


class Catalog:
    """One release at one moment. Never modified after it is built."""

    def __init__(self, codename, apps):
        self.codename = codename
        self.version, self.nickname = RELEASES[codename]
        self.apps = apps
        self.visible = [a for a in apps.values() if not a.technical]

    def in_category(self, slug, technical=False):
        return [a for a in self.apps.values() if a.category == slug and (technical or not a.technical)]

    def counts(self):
        counts = dict.fromkeys(CATEGORIES, 0)
        for app in self.visible:
            counts[app.category] += 1
        return counts

    def search(self, query):
        words = query.lower().split()
        if not words:
            return []
        hits = []
        for app in self.apps.values():
            text = app.search_text
            description = app.stanza.get("Description", "").lower()
            if not all(w in text or w in description for w in words):
                continue
            rank = (
                app.package != query.lower() and app.name.lower() != query.lower(),
                app.technical,
                not all(w in app.package or w in app.name.lower() for w in words),
                not all(w in text for w in words),
                -app.popularity,
                app.name.lower(),
            )
            hits.append((rank, app))
        return [app for _, app in sorted(hits, key=lambda hit: hit[0])]


class CatalogStore:
    """Hands out the current Catalog per release, reloading when it changes."""

    def __init__(self, www, metadata_dirs, media_dirs, check_interval=5.0):
        self.www = Path(www)
        self.metadata_dirs = [Path(d) for d in metadata_dirs]
        self.media_dirs = [Path(d) for d in media_dirs]
        self.check_interval = check_interval
        self._lock = threading.Lock()
        self._cache = {}  # codename -> [stamp, catalog, time of last check]

    def releases(self):
        return [c for c in RELEASES if (self.www / "dists" / c / "Release").is_file()]

    def get(self, codename):
        if codename not in RELEASES:
            return None
        entry = self._cache.get(codename)
        now = time.monotonic()
        if entry and now - entry[2] < self.check_interval:
            return entry[1]
        with self._lock:
            entry = self._cache.get(codename) or [None, None, 0]
            stamp = self._stamp(codename)
            if stamp is None:
                self._cache.pop(codename, None)
                return None
            if stamp != entry[0]:
                try:
                    entry = [stamp, self._load(codename), now]
                except (OSError, ValueError, EOFError) as error:
                    # Most likely reprepro is half way through an export. Keep
                    # serving the previous catalogue and look again next time.
                    log.warning("keeping the old %s catalogue: %s", codename, error)
                    if entry[1] is None:
                        return None
            entry = [entry[0], entry[1], now]
            self._cache[codename] = entry
            return entry[1]

    def _stamp(self, codename):
        files = [self.www / "dists" / codename / "Release"]
        for base in self.metadata_dirs:
            files += [base, base / codename, base / codename / "app-install.json"]
            files += sorted(base.glob("*.json"))
        for base in self.media_dirs:
            files += [base / "icons", base / "screenshots", *sorted((base / "screenshots").glob("*"))]
        stamp = []
        for path in files:
            try:
                stat = path.stat()
                stamp.append((str(path), stat.st_mtime_ns, stat.st_size))
            except FileNotFoundError:
                pass
        return stamp if stamp and stamp[0][0] == str(files[0]) else None

    def _load(self, codename):
        started = time.monotonic()
        dist = self.www / "dists" / codename
        release = parse_release(dist / "Release")
        apps = {}
        for component in release["Components"].split():
            for arch in release["Architectures"].split():
                name = f"{component}/binary-{arch}/Packages.gz"
                if arch == "source" or name not in release["sha256"]:
                    continue
                raw = (dist / name).read_bytes()
                if hashlib.sha256(raw).hexdigest() != release["sha256"][name]:
                    raise ValueError(f"{name} does not match Release")
                for stanza in parse_stanzas(gzip.decompress(raw).decode("utf-8", "replace")):
                    self._add(apps, stanza, component, arch)
        self._decorate(codename, apps)
        log.info("%s: %d packages in %.1fs", codename, len(apps), time.monotonic() - started)
        return Catalog(codename, dict(sorted(apps.items(), key=lambda kv: kv[1].name.lower())))

    @staticmethod
    def _add(apps, stanza, component, arch):
        package = stanza["Package"]
        if not NAME_RE.match(package):
            return
        app = apps.get(package)
        if app is None:
            app = apps[package] = App(package, stanza, component)
        elif version_key(stanza["Version"]) > version_key(app.version):
            app.stanza, app.component = stanza, component
        old = app.builds.get(arch)
        if old is None or version_key(stanza["Version"]) > version_key(old["Version"]):
            app.builds[arch] = stanza

    def _decorate(self, codename, apps):
        """Layer friendly names, categories, icons and screenshots on top.

        Weakest first: archive section, Ubuntu's own app-install-data, Retro-*
        fields inside the .deb, then the curated JSON files.
        """
        installed_data = {}
        curated = {}
        for base in self.metadata_dirs:
            path = base / codename / "app-install.json"
            if path.is_file():
                installed_data.update(json.loads(path.read_text(encoding="utf-8")))
            for path in sorted(base.glob("*.json")):
                try:
                    curated.setdefault(path.stem, {}).update(json.loads(path.read_text(encoding="utf-8")))
                except ValueError as error:
                    log.error("ignoring %s: %s", path, error)

        icons, shots = {}, {}
        for base in self.media_dirs:
            for path in sorted((base / "icons").glob("*.png")):
                icons.setdefault(path.stem, f"/media/icons/{path.name}")
            for path in sorted((base / "screenshots").glob("*/*")):
                if path.suffix.lower() in (".png", ".jpg", ".gif"):
                    shots.setdefault(path.parent.name, []).append(
                        f"/media/screenshots/{path.parent.name}/{path.name}")

        for app in apps.values():
            stanza = app.stanza
            section = stanza.get("Section", "").rsplit("/", 1)[-1]
            fields = {k[6:].lower(): v for k, v in stanza.items() if k.startswith("Retro-")}
            known = {**installed_data.get(app.package, {}), **fields, **curated.get(app.package, {})}

            app.name = known.get("name") or app.package
            app.summary = known.get("summary") or sentence_case(stanza.get("Description", "").partition("\n")[0])
            app.note = known.get("note", "")
            app.popularity = int(known.get("popularity", 0))
            category = known.get("category", "")
            app.category = category if category in CATEGORIES else SECTION_CATEGORY.get(section, "accessories")
            app.icon = icons.get(app.package) or f"/static/img/cat-{app.category}.png"
            app.screenshots = shots.get(app.package, [])
            app.technical = not known and not app.is_retro and (
                bool(installed_data)
                or section in TECHNICAL_SECTIONS
                or stanza.get("Priority") in ("required", "important", "standard")
                or bool(TECHNICAL_NAME.search(app.package))
            )


def sentence_case(text):
    """Packages describe themselves in lower case. Leaves names like iPod or x11 alone."""
    first = text.split(" ", 1)[0]
    return text[:1].upper() + text[1:] if first.isalpha() and first.islower() else text


def parse_release(path):
    """Read the Release file into a dict, with its SHA256 table as {name: hash}."""
    fields, table = {}, None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith(" "):
            if table == "SHA256":
                digest, _size, name = line.split()
                fields["sha256"][name] = digest
        elif ":" in line:
            table, _, value = line.partition(":")
            fields[table] = value.strip()
            if table == "SHA256":
                fields["sha256"] = {}
    if not {"sha256", "Components", "Architectures"} <= fields.keys():
        raise ValueError(f"{path} is incomplete")
    return fields

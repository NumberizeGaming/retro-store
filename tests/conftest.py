import gzip
import hashlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "storefront"))


def stanza(package, version="1.0-1", arch="i386", section="games", **extra):
    fields = {
        "Package": package, "Version": version, "Architecture": arch, "Section": section,
        "Priority": "optional", "Maintainer": "Test Person <test@example.org>",
        "Installed-Size": "120", "Size": "34567",
        "Filename": f"pool/main/{package}_{version}_{arch}.deb",
        "Description": f"{package} short text\n First paragraph.\n .\n  * a bullet",
    }
    fields.update({k.replace("_", "-"): v for k, v in extra.items()})
    return "".join(f"{k}: {v}\n" for k, v in fields.items())


class FakeRepo:
    """Writes the same files reprepro does, so tests run without it."""

    def __init__(self, www):
        self.www = www
        self.indexes = {}

    def publish(self, component, arch, stanzas):
        self.indexes[f"{component}/binary-{arch}/Packages.gz"] = gzip.compress("\n".join(stanzas).encode())
        dist = self.www / "dists" / "lucid"
        table = ""
        for name, data in self.indexes.items():
            path = dist / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            table += f" {hashlib.sha256(data).hexdigest()} {len(data)} {name}\n"
        (dist / "Release").write_text(
            "Codename: lucid\nArchitectures: i386 amd64 source\n"
            f"Components: main universe retro-extras\nSHA256:\n{table}")


@pytest.fixture
def repo(tmp_path):
    fake = FakeRepo(tmp_path / "www")
    fake.publish("main", "i386", [
        stanza("ca-certificates", "20090814", "all", "misc"),
        stanza("libc6", section="libs"),
        stanza("coolgame", "2.0-1"),
    ])
    fake.publish("main", "amd64", [stanza("coolgame", "2.0-1", "amd64")])
    fake.publish("retro-extras", "i386", [
        stanza("retrotool", section="utils", Retro_Name="Retro Tool", Retro_Category="retro-patches",
               Description="<script>alert(1)</script>"),
    ])
    return fake


@pytest.fixture
def client(repo, tmp_path):
    from retrostore.app import create_app
    app = create_app(WWW=repo.www, METADATA=[ROOT / "storefront" / "metadata"], MEDIA=[tmp_path / "media"],
                     REVIEWS_DB=tmp_path / "reviews.db", SECRET="test", CHECK_INTERVAL=0)
    return app.test_client()

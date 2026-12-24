import re
from html import unescape

import pytest
from conftest import stanza

from retrostore.catalog import sentence_case
from retrostore.debian import description_blocks, parse_stanzas, version_key

LUCID = "Mozilla/5.0 (X11; U; Linux i686; en-US; rv:1.9.2.3) Gecko/20100423 Ubuntu/10.04 (lucid) Firefox/3.6.3"


@pytest.mark.parametrize("low, high", [
    ("1.0", "1.1"), ("1.9", "1.10"), ("1.0~rc1", "1.0"), ("1.0~~", "1.0~"), ("9.9", "1:0.1"),
    ("1.0-1", "1.0-1ubuntu1"), ("1.0", "1.0-1"), ("1.0-1~lucid1", "1.0-1"), ("1.0a", "1.0+"),
    ("0.7.25.3ubuntu7", "0.7.25.3ubuntu9.17.1"), ("20090814", "20141019ubuntu0.10.04.1"),
])
def test_version_order(low, high):
    assert version_key(low) < version_key(high)


def test_equal_versions():
    assert version_key("0:1.0") == version_key("1.0")
    assert version_key("1.0-0") == version_key("1.0")


@pytest.mark.parametrize("text, shown", [
    ("interactive processes viewer", "Interactive processes viewer"), ("iPod tool", "iPod tool"),
    ("x11 fonts", "x11 fonts"), ("GNU tool", "GNU tool"), ("", ""),
])
def test_summary_case(text, shown):
    assert sentence_case(text) == shown


def test_multiline_stanza():
    (found,) = parse_stanzas("Package: a\nVersion: 1\nDescription: x\n one\n .\n two\n")
    assert found["Description"] == "x\n one\n .\n two"
    assert description_blocks(" one\n more\n .\n  verbatim") == [("p", "one more"), ("pre", " verbatim")]


def test_front_page_goes_to_the_visitors_release(client):
    assert client.get("/", headers={"User-Agent": LUCID}).location.endswith("/lucid/")
    assert client.get("/lucid/").status_code == 200


def test_app_page_has_install_link_and_command(client):
    page = client.get("/lucid/app/coolgame").text
    assert '<a class="button" href="apt://coolgame">Install Now</a>' in page
    assert "sudo apt-get install coolgame" in page
    assert "/ubuntu/pool/main/coolgame_2.0-1_amd64.deb" in page
    assert "test@example.org" not in page


def test_package_text_is_escaped(client):
    page = client.get("/lucid/app/retrotool").text
    assert "Retro Tool" in page and "<script>alert" not in page and "&lt;script&gt;" in page


def test_libraries_are_hidden_until_asked_for(client):
    assert "libc6" not in client.get("/lucid/category/accessories").text
    assert "Show 1 technical item<" in client.get("/lucid/category/accessories").text
    assert "libc6" in client.get("/lucid/category/accessories?technical=1").text


def test_categories_and_search(client):
    assert "Root Certificates" in client.get("/lucid/category/retro-patches").text
    assert "Retro Tool" in client.get("/lucid/category/retro-patches").text
    assert "/lucid/app/coolgame" in client.get("/lucid/search?q=COOL").text
    assert "No results" in client.get("/lucid/search?q=zzz").text


def test_setup_page_offers_client_and_extras(client, repo):
    page = client.get("/lucid/setup").text
    assert "Download retro-store-client" not in page and "Optional extras" not in page
    repo.publish("retro-extras", "i386", [
        stanza("retro-store-client", "1.0", "all", "admin", SHA256="c0ffee"),
        stanza("retro-web", "1.0-1", "all", "web", Retro_Name="Retro Web", Retro_Summary="Opens HTTPS sites"),
    ])
    page = client.get("/lucid/setup").text
    assert "/ubuntu/pool/main/retro-store-client_1.0_all.deb" in page and "c0ffee" in page
    assert 'href="apt://retro-web"' in page and "Opens HTTPS sites" in page
    assert "retro-curl" not in page  # not published, so not offered


def test_long_commands_wrap_and_stay_whole(client):
    page = client.get("/lucid/setup").text
    long = [unescape(text) for text in re.findall(r'<textarea class="command"[^>]*>([^<]*)</textarea>', page)]
    assert len(long) == 2 and not any("\n" in text for text in long)
    assert re.match(r'echo "deb http://[^/ ]+/ubuntu lucid main universe retro-extras" \| sudo tee /etc/apt/sources\.list$', long[0])
    assert long[1].endswith("| sudo apt-key add -")
    assert 'class="command" readonly value="sudo apt-get update"' in page


def test_download_size_mentions_dependencies(client, repo):
    repo.publish("universe", "i386", [stanza("alone"), stanza("needy", Depends="libc6")])
    assert "any packages it needs" in client.get("/lucid/app/needy").text
    assert "any packages it needs" not in client.get("/lucid/app/alone").text


def test_store_follows_the_repository(client, repo):
    assert client.get("/lucid/app/newgame").status_code == 404
    repo.publish("universe", "i386", [stanza("newgame")])
    assert client.get("/lucid/app/newgame").status_code == 200


def test_half_written_index_keeps_the_old_catalogue(client, repo):
    assert client.get("/lucid/app/coolgame").status_code == 200
    (repo.www / "dists/lucid/main/binary-i386/Packages.gz").write_bytes(b"partial")
    release = repo.www / "dists/lucid/Release"
    release.write_text(release.read_text() + "\n")
    assert client.get("/lucid/app/coolgame").status_code == 200


def test_missing_architecture_warns(client):
    agent = LUCID.replace("i686", "x86_64")
    assert "no amd64 build" in client.get("/lucid/app/retrotool", headers={"User-Agent": agent}).text
    assert "no amd64 build" not in client.get("/lucid/app/coolgame", headers={"User-Agent": agent}).text


@pytest.mark.parametrize("url", ["/hardy/", "/nope/", "/lucid/app/nope", "/lucid/category/nope",
                                 "/media/../retrostore/app.py"])
def test_not_found(client, url):
    assert client.get(url).status_code == 404


def test_media_stays_inside_its_folder(client, tmp_path):
    (tmp_path / "media" / "icons").mkdir(parents=True)
    (tmp_path / "media" / "icons" / "a.png").write_bytes(b"icon")
    (tmp_path / "private.txt").write_text("secret")
    assert client.get("/media/icons/a.png").data == b"icon"
    # Set the raw path: the test client would tidy "../" away before sending it.
    assert client.get("/", environ_overrides={"PATH_INFO": "/media/../private.txt"}).status_code == 404


def post(client, **form):
    page = client.get("/lucid/app/coolgame").text
    token = re.search(r'name="token" value="([^"]+)"', page).group(1)
    return client.post("/lucid/app/coolgame", data={"token": token, **form})


def test_review_is_saved_and_replaced(client):
    assert post(client, stars="2", author="Ann", comment="Slow").status_code == 303
    assert post(client, stars="4", author="Ann", comment="Faster <b>now</b>").status_code == 303
    page = client.get("/lucid/app/coolgame").text
    assert "Faster &lt;b&gt;now" in page and "Slow" not in page and "4.0 out of 5" in page


@pytest.mark.parametrize("form", [
    {"stars": ""}, {"stars": "9"}, {"stars": "5", "comment": "x" * 1001},
    {"stars": "5", "token": ""}, {"stars": "5", "token": "1.abc"}, {"stars": "5", "token": "é.é"},
])
def test_bad_reviews_are_refused(client, form):
    assert post(client, **form).status_code == 400
    assert "Nobody has reviewed this yet" in client.get("/lucid/app/coolgame").text


def test_bots_that_fill_the_hidden_field_are_ignored(client):
    assert post(client, stars="5", website="http://spam").status_code == 303
    assert "Nobody has reviewed this yet" in client.get("/lucid/app/coolgame").text

"""Flask routes. Every page is plain server-rendered HTML 4.01."""
import os
import re
import secrets
from pathlib import Path

from flask import Flask, abort, redirect, render_template, request, send_from_directory, url_for
from werkzeug.exceptions import NotFound
from werkzeug.middleware.proxy_fix import ProxyFix

from .catalog import CATEGORIES, RELEASES, CatalogStore
from .reviews import Reviews

HERE = Path(__file__).resolve().parent.parent
PER_PAGE = 25
CLIENT_PACKAGE = "retro-store-client"
# Offered on the setup page once they are published. See build/recipes.
EXTRAS = ["retro-web", "ca-certificates-retro", "retro-curl"]


def create_app(**overrides):
    root = Path(os.environ.get("RETRO_ROOT", "/srv/retro-store"))
    app = Flask(__name__, template_folder=HERE / "templates", static_folder=HERE / "static")
    app.config.update(
        WWW=root / "www" / "ubuntu",
        METADATA=[root / "metadata", HERE / "metadata"],  # later wins
        MEDIA=[HERE / "media", root / "media"],           # first wins
        REVIEWS_DB=root / "data" / "reviews.db",
        SITE_NAME=os.environ.get("RETRO_SITE_NAME", "Retro Ubuntu App Store"),
        DEFAULT_RELEASE=os.environ.get("RETRO_DEFAULT_RELEASE", "lucid"),
        # Without a fixed secret, forms break on restart and across workers.
        SECRET=os.environ.get("RETRO_SECRET") or secrets.token_hex(32),
        CHECK_INTERVAL=5.0,
        MAX_CONTENT_LENGTH=16 * 1024,
    )
    app.config.update(overrides)
    app.jinja_env.trim_blocks = app.jinja_env.lstrip_blocks = True
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    catalogs = CatalogStore(app.config["WWW"], app.config["METADATA"], app.config["MEDIA"],
                            app.config["CHECK_INTERVAL"])
    reviews = Reviews(app.config["REVIEWS_DB"], app.config["SECRET"].encode())

    def catalog_or_404(codename):
        return catalogs.get(codename) or abort(404)

    def visitor():
        """What the browser says it runs on: (release or None, architecture or None)."""
        agent = request.headers.get("User-Agent", "")
        release = next((c for c, (version, _) in RELEASES.items()
                        if f"Ubuntu/{version.split()[0]}" in agent or f"({c})" in agent), None)
        arch = ("amd64" if re.search(r"Linux x86_64|Linux amd64", agent)
                else "i386" if re.search(r"Linux i[3-6]86", agent) else None)
        return release, arch

    @app.context_processor
    def shared():
        return dict(site_name=app.config["SITE_NAME"], categories=CATEGORIES, all_releases=RELEASES,
                    releases=catalogs.releases(), host=request.host)

    @app.template_filter("filesize")
    def filesize(size):
        size = int(size or 0)
        return f"{size / 1e6:.1f} MB" if size >= 1e6 else f"{max(size / 1e3, 0.1):.1f} kB"

    @app.template_filter("day")
    def day(stamp):
        import datetime
        return datetime.datetime.fromtimestamp(stamp, datetime.timezone.utc).strftime("%d %B %Y").lstrip("0")

    def listing(catalog, apps, template, **extra):
        pages = max(1, -(-len(apps) // PER_PAGE))
        page = min(max(request.args.get("page", 1, type=int), 1), pages)
        return render_template(template, catalog=catalog, total=len(apps), page=page, pages=pages,
                               apps=apps[(page - 1) * PER_PAGE:page * PER_PAGE],
                               ratings=reviews.ratings(catalog.codename), **extra)

    @app.get("/")
    def index():
        available = catalogs.releases()
        for codename in (visitor()[0], app.config["DEFAULT_RELEASE"], *available):
            if codename in available:
                return redirect(url_for("home", codename=codename))
        return render_template("message.html", title="Nothing published yet",
                               text="The repository has no releases. Run scripts/init-repo.sh."), 503

    @app.get("/<codename>/")
    def home(codename):
        catalog = catalog_or_404(codename)
        ratings = reviews.ratings(codename)
        rated = [catalog.apps[p] for p in ratings if p in catalog.apps]
        rated.sort(key=lambda a: (-ratings[a.package][0], -ratings[a.package][1], a.name.lower()))
        return render_template("home.html", catalog=catalog, counts=catalog.counts(), ratings=ratings,
                               retro=[a for a in catalog.visible if a.is_retro][:8], rated=rated[:8])

    @app.get("/<codename>/category/<slug>")
    def category(codename, slug):
        catalog = catalog_or_404(codename)
        if slug not in CATEGORIES:
            abort(404)
        technical = request.args.get("technical") == "1"
        apps = catalog.in_category(slug, technical)
        hidden = 0 if technical else len(catalog.in_category(slug, True)) - len(apps)
        return listing(catalog, apps, "category.html", slug=slug, technical=technical, hidden=hidden)

    @app.get("/<codename>/search")
    def search(codename):
        catalog = catalog_or_404(codename)
        query = request.args.get("q", "").strip()[:80]
        return listing(catalog, catalog.search(query), "search.html", query=query)

    def app_page(catalog, item, status=200, **extra):
        found = reviews.for_app(catalog.codename, item.package)
        rating = reviews.ratings(catalog.codename).get(item.package)
        release, arch = visitor()
        warning = ""
        if release and release != catalog.codename:
            warning = (f"You seem to be running Ubuntu {RELEASES[release][0]}, "
                       f"but this page is for {catalog.version}.")
        elif release and arch and arch not in item.builds:
            warning = f"There is no {arch} build of this package, which is what you seem to be running."
        token = reviews.token(catalog.codename, item.package, request.remote_addr or "")
        return render_template("app.html", catalog=catalog, app=item, reviews=found, rating=rating,
                               warning=warning, token=token, **extra), status

    @app.get("/<codename>/app/<package>")
    def details(codename, package):
        catalog = catalog_or_404(codename)
        return app_page(catalog, catalog.apps.get(package) or abort(404))

    @app.post("/<codename>/app/<package>")
    def review(codename, package):
        catalog = catalog_or_404(codename)
        item = catalog.apps.get(package) or abort(404)
        form = {key: request.form.get(key, "").strip() for key in ("author", "comment", "stars")}
        address = request.remote_addr or ""
        problem = None
        if not reviews.token_ok(request.form.get("token", ""), codename, package, address):
            problem = "This page was open for too long. Please send your review again."
        elif form["stars"] not in ("1", "2", "3", "4", "5"):
            problem = "Please choose a number of stars."
        elif len(form["author"]) > 40 or len(form["comment"]) > 1000:
            problem = "Names can be 40 characters long and reviews 1000."
        if problem:
            return app_page(catalog, item, 400, problem=problem, form=form)
        if not request.form.get("website"):  # hidden field that only bots fill in
            reviews.add(codename, package, address, form["author"] or "Anonymous",
                        int(form["stars"]), form["comment"])
        return redirect(url_for("details", codename=codename, package=package) + "#reviews", 303)

    @app.get("/<codename>/setup")
    def setup(codename):
        catalog = catalog_or_404(codename)
        return render_template("setup.html", catalog=catalog, client=catalog.apps.get(CLIENT_PACKAGE),
                               extras=[catalog.apps[name] for name in EXTRAS if name in catalog.apps],
                               fingerprint=key_fingerprint(app.config["WWW"] / "retro-archive-keyring.asc"))

    # nginx serves these two itself in production; they are here so the app also
    # works on its own during development.
    @app.get("/media/<path:name>")
    def media(name):
        for base in app.config["MEDIA"]:
            try:
                return send_from_directory(base, name)  # refuses paths outside base
            except NotFound:
                pass
        abort(404)

    @app.get("/healthz")
    def healthz():
        found = {c: len(catalogs.get(c).apps) for c in catalogs.releases() if catalogs.get(c)}
        return {"releases": found}, 200 if found else 503

    @app.errorhandler(404)
    def missing(_error):
        return render_template("message.html", title="Not found",
                               text="There is no such page or package here."), 404

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        return response

    return app


def key_fingerprint(path):
    """V4 fingerprint of an armoured public key, without needing gpg."""
    import base64
    import hashlib
    try:
        lines = path.read_text(encoding="ascii").splitlines()
        body = lines[lines.index("") + 1:]
        data = base64.b64decode("".join(l for l in body if l and l[0] not in "=-"))
    except (OSError, ValueError):
        return None
    # First packet: old-format tag 6 with a two-byte length, as gpg writes it.
    if data[:1] != b"\x99":
        return None
    length = int.from_bytes(data[1:3], "big")
    digest = hashlib.sha1(data[:3 + length]).hexdigest().upper()
    return " ".join(digest[i:i + 4] for i in range(0, 40, 4))

"""Star ratings and short reviews, in one SQLite file.

There are no accounts. A visitor gets one review per app, keyed by a hash of
their address, and posting again replaces it.

Hide a review from the server with:
    python3 -m retrostore.reviews <reviews.db> list | hide <id> | show <id>
"""
import hashlib
import hmac
import sqlite3
import sys
import time
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS review (
    id       INTEGER PRIMARY KEY,
    release  TEXT NOT NULL,
    package  TEXT NOT NULL,
    author   TEXT NOT NULL,
    stars    INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5),
    comment  TEXT NOT NULL,
    voter    TEXT NOT NULL,
    created  INTEGER NOT NULL,
    hidden   INTEGER NOT NULL DEFAULT 0,
    UNIQUE (release, package, voter)
);
"""
TOKEN_LIFETIME = 6 * 3600


class Reviews:
    def __init__(self, path, secret=b""):
        self.path = str(path)
        self.secret = secret
        with closing(self._connect()) as db, db:
            db.executescript(SCHEMA)

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def _digest(self, *parts):
        return hmac.new(self.secret, "\0".join(parts).encode(), hashlib.sha256).hexdigest()

    # The token ties a form to one app and one visitor, so another site cannot
    # submit it on their behalf. It needs no cookies and uses the server's clock
    # only, because the visitor's may be years out.
    def token(self, release, package, address, now=None):
        stamp = str(int(now or time.time()))
        return f"{stamp}.{self._digest('form', release, package, address, stamp)}"

    def token_ok(self, token, release, package, address, now=None):
        stamp, _, _ = token.partition(".")
        if not (stamp.isascii() and stamp.isdigit()):
            return False
        age = (now or time.time()) - int(stamp)
        expected = self.token(release, package, address, int(stamp) or 1)
        return 0 <= age <= TOKEN_LIFETIME and hmac.compare_digest(token.encode(), expected.encode())

    def add(self, release, package, address, author, stars, comment):
        voter = self._digest("voter", address)
        with closing(self._connect()) as db, db:
            # A review a moderator has hidden stays hidden when it is edited.
            db.execute(
                "INSERT INTO review (release, package, author, stars, comment, voter, created)"
                " VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT (release, package, voter) DO UPDATE SET author = excluded.author,"
                " stars = excluded.stars, comment = excluded.comment, created = excluded.created",
                (release, package, author, stars, comment, voter, int(time.time())),
            )

    def for_app(self, release, package, limit=50):
        with closing(self._connect()) as db:
            return db.execute(
                "SELECT * FROM review WHERE release = ? AND package = ? AND hidden = 0"
                " ORDER BY created DESC, id DESC LIMIT ?", (release, package, limit)).fetchall()

    def ratings(self, release):
        """{package: (average, count)}"""
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT package, AVG(stars), COUNT(*) FROM review"
                " WHERE release = ? AND hidden = 0 GROUP BY package", (release,)).fetchall()
        return {package: (average, count) for package, average, count in rows}

    def moderate(self, review_id, hidden):
        with closing(self._connect()) as db, db:
            return db.execute("UPDATE review SET hidden = ? WHERE id = ?", (hidden, review_id)).rowcount


def main(argv):
    if len(argv) == 3 and argv[1] in ("hide", "show"):
        changed = Reviews(argv[0]).moderate(int(argv[2]), argv[1] == "hide")
        print("done" if changed else "no such review")
    elif len(argv) == 2 and argv[1] == "list":
        with closing(Reviews(argv[0])._connect()) as db:
            for row in db.execute("SELECT * FROM review ORDER BY id DESC LIMIT 100"):
                state = "hidden" if row["hidden"] else "shown"
                print(f"{row['id']:>5} {state:<6} {row['release']}/{row['package']} "
                      f"{row['stars']}* {row['author']!r}: {row['comment']!r}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

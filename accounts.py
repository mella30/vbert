"""Local account provisioning and SQLite schema for VBert."""
import argparse
import getpass
import hashlib
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("VBERT_DATA_DIR", ROOT / "data")).resolve()
if DATA.is_relative_to(ROOT / "frontend"):
    raise ValueError("Keep private data outside the public frontend directory")


@contextmanager
def database():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "vbert.db")
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        with db:
            yield db
    finally:
        db.close()


def initialize(owner=None):
    """Upgrade the original schema atomically, retaining photo paths and row order."""
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            salt BLOB NOT NULL,
            password_hash BLOB NOT NULL
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL DEFAULT '',
            notes TEXT NOT NULL,
            price_cents INTEGER,
            photo_count INTEGER NOT NULL CHECK(photo_count BETWEEN 1 AND 5),
            user_id INTEGER REFERENCES users(id)
        )""")
        if "user_id" not in {row["name"] for row in db.execute("PRAGMA table_info(articles)")}:
            db.execute("ALTER TABLE articles ADD COLUMN user_id INTEGER REFERENCES users(id)")
        if owner:
            user = db.execute("SELECT id FROM users WHERE username=?", (owner,)).fetchone()
            if user is None:
                raise ValueError("Unknown owner")
            db.execute("UPDATE articles SET user_id=? WHERE user_id IS NULL", (user["id"],))


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256*1024**2)


def create_user(username, password):
    if not re.fullmatch(r"[a-z0-9_-]{1,32}", username) or not 16 <= len(password) <= 256:
        raise ValueError("Use a lowercase login and a password of 16 to 256 characters")
    salt = secrets.token_bytes(16)
    digest = password_hash(password, salt)
    with database() as db:
        db.execute("INSERT INTO users(username,salt,password_hash) VALUES (?,?,?)",
                   (username, salt, digest))


def authenticate(username, password):
    with database() as db:
        row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    digest = password_hash(password, row["salt"] if row else bytes(16))
    if row and secrets.compare_digest(row["password_hash"], digest):
        return row["id"]
    return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create a local VBert account")
    parser.add_argument("username")
    parser.add_argument("--reset", action="store_true", help="Reset an existing account password")
    args = parser.parse_args()
    secret = getpass.getpass("New VBert password (16+ characters): ")
    if secret != getpass.getpass("Repeat password: "):
        parser.error("Passwords do not match")
    initialize()
    if args.reset:
        if not 16 <= len(secret) <= 256:
            parser.error("Use a password of 16 to 256 characters")
        salt = secrets.token_bytes(16)
        with database() as db:
            updated = db.execute("UPDATE users SET salt=?, password_hash=? WHERE username=?",
                                 (salt, password_hash(secret, salt), args.username))
            if not updated.rowcount:
                parser.error("Unknown username")
        print("Restart the web service to end active sessions.")
    else:
        create_user(args.username, secret)

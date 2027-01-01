import sqlite3

import accounts
from api import build_app
from fastapi.testclient import TestClient

ORIGIN = "https://192.168.1.5:8443"
PASSWORD = "a local test password"


def test_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DATA", tmp_path)
    with TestClient(build_app(ORIGIN), base_url=ORIGIN) as client:
        accounts.create_user("test", PASSWORD)
        for path in ["/api/articles", "/app.js", "/api/articles/x/photos/0"]:
            assert client.get(path).status_code == 401
        assert client.get("/").url.path == "/login"
        assert client.get("/docs").status_code == 404
        assert client.get("http://192.168.1.5:8443/").status_code == 403
        assert client.get("https://wrong.example/").status_code == 403
        client.headers.update({"origin": ORIGIN})
        assert "error" in str(client.post("/login", data={"username":"test","password":"bad"}).url)
        assert client.post("/login", data={"username":"test","password":PASSWORD}).url.path == "/"
        assert client.get("/api/me").json() == {"username": "test"}
        assert client.cookies.get("__Host-vbert")
        assert client.post("/logout", headers={"Origin":"https://wrong.example"}).status_code == 403
        assert client.post("/logout").url.path == "/login"
        assert client.get("/api/me").status_code == 401


def test_legacy_rows_are_never_claimed_implicitly(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DATA", tmp_path)
    db = sqlite3.connect(tmp_path/"vbert.db")
    db.execute("CREATE TABLE articles(id TEXT PRIMARY KEY, notes TEXT)")
    db.execute("INSERT INTO articles VALUES ('abc','saved')")
    db.commit()
    accounts.initialize()
    accounts.create_user("test", PASSWORD)
    assert db.execute("SELECT user_id FROM articles").fetchone() == (None,)
    accounts.initialize("test")
    accounts.initialize()
    assert db.execute("SELECT username, notes FROM users JOIN articles ON users.id=articles.user_id").fetchone() == ("test","saved")
    db.close()

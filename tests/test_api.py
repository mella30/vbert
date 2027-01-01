from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import accounts
from api import build_app

PASSWORD = "a local test password"


def login(client, name="alice"):
    client.headers.update({"origin": "http://testserver"})
    client.post("/login", data={"username": name, "password": PASSWORD})
    assert client.get("/api/me").json() == {"username": name}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, "DATA", tmp_path)
    with TestClient(build_app()) as session:
        accounts.create_user("alice", PASSWORD)
        login(session)
        yield session


def test_health_and_docs(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert "/api/health" in client.get("/openapi.json").json()["paths"]
    assert client.get("/docs").status_code == 200


def test_preview_only_serves_frontend_files(client):
    assert "VBert" in client.get("/").text
    assert client.get("/app.js").status_code == 200
    assert client.get("/agent.py").status_code == 404


def photo():
    buf = BytesIO()
    exif = Image.Exif()
    exif[274] = 6
    exif[271] = "private"
    Image.new("RGB", (20, 10)).save(buf, "JPEG", exif=exif)
    return ("photos", ("image.jpg", buf.getvalue(), "image/jpeg"))


def test_create_edit_reopen(client):
    result = client.post("/api/articles", files=[photo()] * 5, data={"notes": " Holz "})
    assert result.status_code == 201, result.text
    item = result.json()
    assert item["notes"] == "Holz" and len(item["photos"]) == 5
    assert item["price_cents"] is None and item["title"] == ""
    url = f"/api/articles/{item['id']}"
    changes = {"notes": "", "title": "Tisch", "price_cents": 3550}
    assert client.put(url, json=changes).status_code == 200
    assert client.put(url, json={**changes, "price_cents": -1}).status_code == 422
    with TestClient(build_app()) as reopened:
        login(reopened)
        assert reopened.get("/api/articles").json() == [{**item, **changes}]
        image = Image.open(BytesIO(reopened.get(item["photos"][4]).content))
        assert image.size == (10, 20) and not image.getexif()
        assert reopened.get("/data/vbert.db").status_code == 404


def test_reject_invalid_uploads(client, tmp_path):
    for files in ([], [photo()] * 6, [photo(), ("photos", ("fake.jpg", b"bad"))]):
        assert client.post("/api/articles", files=files).status_code == 422
    assert client.get("/api/articles").json() == []
    assert not list(tmp_path.rglob("*.jpg"))


def test_account_isolation(client):
    item = client.post("/api/articles", files=[photo()], data={"user_id": 2}).json()
    assert client.get(item["photos"][0]).status_code == 200
    accounts.create_user("bob", PASSWORD)
    login(client, "bob")
    assert client.get("/api/articles").json() == []
    assert client.get(item["photos"][0]).status_code == 404
    changes = {"notes": "wrong owner", "title": "", "price_cents": None}
    assert client.put("/api/articles/" + item["id"], json=changes).status_code == 404
    assert client.post("/api/articles", files=[photo()]).status_code == 201
    login(client)
    assert client.get("/api/articles").json() == [item]

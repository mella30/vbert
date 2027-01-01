"""Local article storage and mobile UI for VBert."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from shutil import rmtree
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from pydantic import BaseModel, ConfigDict, Field

register_heif_opener()
ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("VBERT_DATA_DIR", ROOT / "data")).resolve()
if DATA.is_relative_to(ROOT / "frontend"):
    raise ValueError("Keep private data outside the public frontend directory")

app = FastAPI(title="VBert API", version="0.2.0")


class Health(BaseModel):
    status: Literal["ok"]


@app.get("/api/health")
def health() -> Health:
    """Check that the web process responds independently of model inference."""
    return Health(status="ok")


class ArticleFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(max_length=100)
    notes: str = Field(max_length=1500)
    price_cents: int | None = Field(strict=True, ge=0, le=99_999_900)


class Article(ArticleFields):
    id: UUID
    photos: list[str]


@contextmanager
def database():
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(DATA / "vbert.db")
    db.row_factory = sqlite3.Row
    try:
        with db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS articles (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL,
                    price_cents INTEGER,
                    photo_count INTEGER NOT NULL CHECK(photo_count BETWEEN 1 AND 5)
                )
            """)
            yield db
    finally:
        db.close()


def article(row: sqlite3.Row) -> Article:
    values = dict(row)
    count = values.pop("photo_count")
    return Article(**values, photos=[
        f"/api/articles/{row['id']}/photos/{i}" for i in range(count)
    ])


def save_photo(upload: UploadFile, destination: Path):
    if upload.size is None or upload.size > 20 * 1024**2:
        raise HTTPException(413, "Ein Foto darf höchstens 20 MB groß sein.")
    try:
        with Image.open(upload.file, formats=["JPEG", "PNG", "WEBP", "HEIF"]) as image:
            if image.width * image.height > 55_000_000:
                raise HTTPException(413, "Das Foto hat mehr als 55 Megapixel.")
            image.thumbnail((2560, 2560))
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.info.clear()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Bitte wähle ein gültiges JPEG, HEIC, PNG oder WebP.") from exc
    clean.save(destination, "JPEG", quality=90)


@app.get("/api/articles")
def list_articles() -> list[Article]:
    """List saved articles, newest first."""
    with database() as db:
        return [article(row) for row in db.execute("SELECT * FROM articles ORDER BY rowid DESC")]


@app.post("/api/articles", status_code=201)
def create_article(
    photos: Annotated[list[UploadFile], File(min_length=1, max_length=5)],
    notes: Annotated[str, Form(max_length=1500)] = "",
) -> Article:
    """Save one to five photos with optional notes."""
    key = str(uuid4())
    folder = DATA / "photos" / key
    folder.mkdir(parents=True)
    try:
        for i, photo in enumerate(photos):
            save_photo(photo, folder / f"{i}.jpg")
        with database() as db:
            row = db.execute(
                "INSERT INTO articles(id, notes, photo_count) VALUES (?, ?, ?) RETURNING *",
                (key, notes.strip(), len(photos)),
            ).fetchone()
            return article(row)
    except Exception:
        rmtree(folder, ignore_errors=True)
        raise


@app.put("/api/articles/{key}")
def update_article(key: UUID, fields: ArticleFields) -> Article:
    """Replace editable fields while keeping all photos."""
    with database() as db:
        row = db.execute(
            "UPDATE articles SET title=?, notes=?, price_cents=? WHERE id=? RETURNING *",
            (fields.title, fields.notes, fields.price_cents, str(key)),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Artikel nicht gefunden.")
        return article(row)


@app.get("/api/articles/{key}/photos/{index}", response_class=FileResponse)
def read_photo(key: UUID, index: int):
    """Return one normalized photo."""
    path = DATA / "photos" / str(key) / f"{index}.jpg"
    if not path.is_file():
        raise HTTPException(404, "Foto nicht gefunden.")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


# Register API routes before the catch-all static mount.
app.mount("/", StaticFiles(directory=ROOT / "frontend", html=True), name="frontend")

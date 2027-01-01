"""Local article storage and mobile UI for VBert."""

import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from shutil import rmtree
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener
from pydantic import BaseModel, ConfigDict, Field

import accounts
from access import protect
from accounts import database

register_heif_opener()
router = APIRouter()


@router.get("/api/me")
def me(request: Request):
    with database() as db:
        return dict(db.execute("SELECT username FROM users WHERE id=?",
                               (request.state.user_id,)).fetchone())


class Health(BaseModel):
    status: Literal["ok"]


@router.get("/api/health")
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


def article(row: sqlite3.Row) -> Article:
    values = dict(row)
    values.pop("user_id")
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


@router.get("/api/articles")
def list_articles(request: Request) -> list[Article]:
    """List saved articles, newest first."""
    with database() as db:
        return [article(row) for row in db.execute(
            "SELECT * FROM articles WHERE user_id=? ORDER BY rowid DESC", (request.state.user_id,)
        )]


@router.post("/api/articles", status_code=201)
def create_article(
    request: Request,
    photos: Annotated[list[UploadFile], File(min_length=1, max_length=5)],
    notes: Annotated[str, Form(max_length=1500)] = "",
) -> Article:
    """Save one to five photos with optional notes."""
    key = str(uuid4())
    folder = accounts.DATA / "photos" / key
    folder.mkdir(parents=True)
    try:
        for i, photo in enumerate(photos):
            save_photo(photo, folder / f"{i}.jpg")
        with database() as db:
            row = db.execute(
                "INSERT INTO articles(id, notes, photo_count, user_id) VALUES (?, ?, ?, ?) RETURNING *",
                (key, notes.strip(), len(photos), request.state.user_id),
            ).fetchone()
            return article(row)
    except Exception:
        rmtree(folder, ignore_errors=True)
        raise


@router.put("/api/articles/{key}")
def update_article(request: Request, key: UUID, fields: ArticleFields) -> Article:
    """Replace editable fields while keeping all photos."""
    with database() as db:
        row = db.execute(
            "UPDATE articles SET title=?, notes=?, price_cents=? WHERE id=? AND user_id=? RETURNING *",
            (fields.title, fields.notes, fields.price_cents, str(key), request.state.user_id),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Artikel nicht gefunden.")
        return article(row)


@router.get("/api/articles/{key}/photos/{index}", response_class=FileResponse)
def read_photo(request: Request, key: UUID, index: int):
    """Return one normalized photo."""
    with database() as db:
        owned = db.execute(
            "SELECT 1 FROM articles WHERE id=? AND user_id=? AND ? BETWEEN 0 AND photo_count-1",
            (str(key), request.state.user_id, index),
        ).fetchone()
    if not owned:
        raise HTTPException(404, "Foto nicht gefunden.")
    path = accounts.DATA / "photos" / str(key) / f"{index}.jpg"
    if not path.is_file():
        raise HTTPException(404, "Foto nicht gefunden.")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})


@asynccontextmanager
async def lifespan(app):
    accounts.initialize()
    yield


def build_app(origin=None):
    web = FastAPI(title="VBert API", version="0.3.0", lifespan=lifespan)
    protect(web, origin)
    web.include_router(router)
    web.mount("/", StaticFiles(directory=accounts.ROOT / "frontend", html=True), name="frontend")
    return web


app = build_app()

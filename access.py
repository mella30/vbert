"""Single-process browser sessions for the private VBert application."""

import os
import secrets
from collections import deque
from ipaddress import IPv4Address
from time import monotonic

from fastapi import FastAPI, Form, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

import accounts

LIFETIME = 12 * 3600


def protect(app: FastAPI, origin: str | None = None):
    # Sessions intentionally expire on server restart.
    sessions = {}
    attempts = deque()
    secure = origin is not None
    cookie = "__Host-vbert" if secure else "vbert_dev"

    @app.middleware("http")
    async def guard(request: Request, call_next):
        site = str(request.base_url).rstrip("/")
        if secure:
            if site != origin or request.url.scheme != "https":
                return Response(status_code=403)
        elif request.url.hostname not in {"localhost", "127.0.0.1", "testserver"}:
            return Response(status_code=403)
        if request.method not in {"GET", "HEAD"} and request.headers.get("origin") != site:
            return Response(status_code=403)
        path = request.url.path
        if secure and path.startswith(("/docs", "/redoc", "/openapi.json")):
            return Response(status_code=404)
        token = request.cookies.get(cookie)
        user_id, expiry = sessions.get(token, (None, 0))
        if expiry <= monotonic():
            sessions.pop(token, None)
            user_id = None
        if path not in {"/login", "/style.css"} and user_id is None:
            if path == "/":
                return RedirectResponse("/login", status_code=303)
            return Response(status_code=401)
        request.state.user_id = user_id
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/login", include_in_schema=False)
    def login_page():
        return FileResponse(accounts.ROOT / "frontend/login.html")

    @app.post("/login", include_in_schema=False)
    async def login(request: Request, username: str = Form(max_length=32),
                    password: str = Form(max_length=256)):
        from starlette.concurrency import run_in_threadpool

        now = monotonic()
        while attempts and attempts[0] <= now - 60:
            attempts.popleft()
        if len(attempts) >= 8:
            return RedirectResponse("/login?error=wait", status_code=303)
        attempts.append(now)
        uid = await run_in_threadpool(accounts.authenticate, username.strip().lower(), password)
        if uid is None:
            return RedirectResponse("/login?error=login", status_code=303)
        sessions.pop(request.cookies.get(cookie), None)
        for key, (_, expiry) in list(sessions.items()):
            if expiry <= now:
                sessions.pop(key)
        token = secrets.token_urlsafe(32)
        sessions[token] = (uid, now + LIFETIME)
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(cookie, token, max_age=LIFETIME, secure=secure, httponly=True, samesite="lax")
        return response

    @app.post("/logout", include_in_schema=False)
    async def logout(request: Request):
        sessions.pop(request.cookies.get(cookie), None)
        response = RedirectResponse("/login", status_code=303)
        response.delete_cookie(cookie, secure=secure, httponly=True)
        return response


def create_app():
    from api import build_app

    host = IPv4Address(os.environ["VBERT_IP"])
    return build_app(f"https://{host}:8443")

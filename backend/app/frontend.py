"""Serving the built web page from the same server as the API, so the app is one program."""

import base64
import hashlib
import os
import re
from pathlib import Path
from typing import Optional

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

DEFAULT_DIRECTORY = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def find_directory() -> Optional[Path]:
    """The built page: SUDORANK_FRONTEND_DIR, or frontend/dist next to the backend. None if not built."""
    directory = Path(os.environ.get("SUDORANK_FRONTEND_DIR") or DEFAULT_DIRECTORY)
    return directory if (directory / "index.html").is_file() else None


def content_security_policy(directory: Path) -> str:
    """
    What the page may load: only files from this server, plus the page's own small
    inline script (allowed by its fingerprint, so injected scripts still are not).
    """
    html = (directory / "index.html").read_text(encoding="utf-8")
    hashes = [
        "'sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode() + "'"
        for body in re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S)
        if body.strip()
    ]
    return "; ".join([
        "default-src 'self'",
        "script-src 'self' " + " ".join(hashes),
        "style-src 'self'",
        "img-src 'self' data:",
        "font-src 'self' data:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])


def mount(app: FastAPI, directory: Path) -> None:
    """Serve the page at / and its files; added last so every /api address keeps working."""
    app.mount("/", StaticFiles(directory=directory, html=True), name="frontend")

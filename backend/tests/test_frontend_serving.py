"""Serving the built web page from the backend, and what the page is allowed to load."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import frontend
from app.middleware import SecurityHeaders

INLINE = "document.documentElement.dataset.theme = 'light';"
PAGE = f'<html><head><script>{INLINE}</script><script type="module" src="/assets/app.js"></script></head><body></body></html>'


@pytest.fixture()
def built_page(tmp_path):
    (tmp_path / "index.html").write_text(PAGE)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('hi')")
    return tmp_path


def make_app(directory, hsts=False):
    app = FastAPI()

    @app.get("/api/ping")
    def ping():
        return {"pong": True}

    app.add_middleware(SecurityHeaders, content_security_policy=frontend.content_security_policy(directory), hsts=hsts)
    frontend.mount(app, directory)
    return TestClient(app)


def test_page_and_files_are_served_and_the_api_still_wins(built_page):
    client = make_app(built_page)
    assert client.get("/").text == PAGE
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/api/ping").json() == {"pong": True}
    assert client.get("/api/nothing-here").status_code == 404


def test_the_page_may_only_run_its_own_scripts(built_page):
    policy = make_app(built_page).get("/").headers["content-security-policy"]
    assert "default-src 'self'" in policy and "object-src 'none'" in policy and "frame-ancestors 'none'" in policy
    assert "https:" not in policy and "unsafe-inline" not in policy and "unsafe-eval" not in policy
    # The one inline script is allowed by fingerprint; scripts someone injects are not.
    import base64, hashlib
    fingerprint = base64.b64encode(hashlib.sha256(INLINE.encode()).digest()).decode()
    assert f"'sha256-{fingerprint}'" in policy


def test_api_replies_are_not_given_the_page_policy(built_page):
    reply = make_app(built_page).get("/api/ping")
    assert "content-security-policy" not in reply.headers
    assert reply.headers["cache-control"] == "no-store"


def test_hsts_only_when_asked(built_page):
    assert "strict-transport-security" not in make_app(built_page).get("/").headers
    assert "max-age" in make_app(built_page, hsts=True).get("/").headers["strict-transport-security"]


def test_directory_is_found_only_when_built(tmp_path, monkeypatch):
    monkeypatch.setenv("SUDORANK_FRONTEND_DIR", str(tmp_path))
    assert frontend.find_directory() is None  # no index.html yet
    (tmp_path / "index.html").write_text(PAGE)
    assert frontend.find_directory() == tmp_path

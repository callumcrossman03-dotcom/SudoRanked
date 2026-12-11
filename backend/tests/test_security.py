"""Rate limits, protective headers, size limits, production settings and database outages."""
import asyncio
import importlib
import sys

import pytest
from sqlalchemy.exc import OperationalError

from app import auth, database, main, ratelimit
from app.middleware import LimitRequestSize


# ---- the limiter itself ----
class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def test_limiter_allows_up_to_the_limit_then_waits():
    clock = Clock()
    limiter = ratelimit.AttemptLimiter(limit=3, window=60, clock=clock)
    for _ in range(3):
        assert limiter.wait_time("a") == 0
        limiter.record("a")
    assert limiter.wait_time("a") == pytest.approx(60)
    clock.now += 45
    assert limiter.wait_time("a") == pytest.approx(15)
    clock.now += 15
    assert limiter.wait_time("a") == 0  # the oldest attempt has expired


def test_limiter_keeps_keys_separate_and_can_be_cleared():
    limiter = ratelimit.AttemptLimiter(limit=1, window=60, clock=Clock())
    limiter.record("a")
    assert limiter.wait_time("a") > 0
    assert limiter.wait_time("b") == 0
    limiter.clear("a")
    assert limiter.wait_time("a") == 0


def test_limiter_memory_stays_bounded(monkeypatch):
    monkeypatch.setattr(ratelimit, "MAX_KEYS", 50)
    limiter = ratelimit.AttemptLimiter(limit=1, window=60, clock=Clock())
    for i in range(500):
        limiter.record(f"name-{i}")
    assert len(limiter._events) <= 50


# ---- login ----
def wrong_logins(client, name, how_many):
    return [client.post("/api/auth/login", data={"username": name, "password": f"wrong-{i}"}).status_code
            for i in range(how_many)]


def test_repeated_wrong_passwords_are_refused_even_for_the_right_one(client, register_user):
    register_user("victim")
    assert wrong_logins(client, "victim", 5) == [401] * 5
    refused = client.post("/api/auth/login", data={"username": "victim", "password": "hunter22"})
    assert refused.status_code == 429
    assert int(refused.headers["retry-after"]) > 0
    assert "Try again in 15 minutes" in refused.json()["detail"]


def test_capitals_do_not_reset_the_count(client, register_user):
    register_user("victim")
    wrong_logins(client, "victim", 5)
    assert client.post("/api/auth/login", data={"username": "VICTIM", "password": "hunter22"}).status_code == 429


def test_another_player_is_not_affected(client, register_user):
    register_user("victim"); register_user("bystander")
    wrong_logins(client, "victim", 5)
    assert client.post("/api/auth/login", data={"username": "bystander", "password": "hunter22"}).status_code == 200


def test_a_good_login_clears_earlier_mistakes(client, register_user):
    register_user("forgetful")
    wrong_logins(client, "forgetful", 4)
    assert client.post("/api/auth/login", data={"username": "forgetful", "password": "hunter22"}).status_code == 200
    assert wrong_logins(client, "forgetful", 4) == [401] * 4  # the count started again


def test_one_address_cannot_try_endless_different_names(client, monkeypatch):
    monkeypatch.setattr(ratelimit, "LOGIN_BY_ADDRESS", ratelimit.AttemptLimiter(limit=10, window=900))
    codes = [client.post("/api/auth/login", data={"username": f"nobody{i}", "password": "x"}).status_code for i in range(12)]
    assert codes[:10] == [401] * 10 and codes[10:] == [429, 429]


def test_unknown_names_still_run_a_password_check(client, monkeypatch):
    calls = []
    real = auth.verify_password
    monkeypatch.setattr(auth, "verify_password", lambda plain, hashed: calls.append(hashed) or real(plain, hashed))
    assert client.post("/api/auth/login", data={"username": "nobody_here", "password": "whatever1"}).status_code == 401
    assert calls == [auth.DUMMY_HASH]


def test_proxy_address_is_only_trusted_when_asked(client, register_user, monkeypatch):
    register_user("victim")
    headers = {"X-Forwarded-For": "1.1.1.1"}
    post = lambda ip: client.post("/api/auth/login", data={"username": "victim", "password": "bad"}, headers={"X-Forwarded-For": ip})
    for _ in range(5):
        post("9.9.9.9")
    assert post("1.1.1.1").status_code == 429  # not trusted: all requests look the same
    ratelimit.reset_all()
    monkeypatch.setenv("SUDORANK_TRUST_PROXY", "1")
    for _ in range(5):
        post("9.9.9.9")
    assert post("1.1.1.1").status_code == 401  # a different person behind the proxy
    assert post("9.9.9.9").status_code == 429


# ---- practice puzzles ----
def test_practice_puzzles_are_limited_per_player(client, register_user, monkeypatch):
    monkeypatch.setattr(ratelimit, "PRACTICE_CREATE", ratelimit.AttemptLimiter(limit=3, window=60))
    first, second = register_user("one"), register_user("two")
    codes = [client.post("/api/practice/new?difficulty=easy", headers=first).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert client.post("/api/practice/new?difficulty=easy", headers=second).status_code == 200


# ---- headers and size ----
def test_replies_carry_protective_headers(client):
    reply = client.get("/api/auth/me")  # even refusals
    assert reply.headers["x-content-type-options"] == "nosniff"
    assert reply.headers["x-frame-options"] == "DENY"
    assert reply.headers["referrer-policy"] == "no-referrer"
    assert reply.headers["cache-control"] == "no-store"


def test_oversized_requests_are_refused_by_declared_size(client):
    reply = client.post("/api/auth/register", content=b"x" * 70_000, headers={"Content-Type": "application/json"})
    assert reply.status_code == 413
    assert reply.headers["x-content-type-options"] == "nosniff"  # the protections still apply


def test_oversized_requests_are_refused_even_without_a_declared_size():
    sent, delivered = [], []

    async def app(scope, receive, send):
        while (await receive()).get("more_body"):
            delivered.append(1)
        raise AssertionError("the app should never get the whole body")

    chunks = [{"type": "http.request", "body": b"x" * 40_000, "more_body": True} for _ in range(3)]

    async def receive():
        return chunks.pop(0)

    async def send(message):
        sent.append(message)

    asyncio.run(LimitRequestSize(app)({"type": "http", "headers": [], "path": "/"}, receive, send))
    assert sent[0]["status"] == 413
    assert len(delivered) <= 2


def test_ordinary_sized_requests_still_work(client, register_user):
    register_user("normal")  # a real sign-up and login are a few hundred bytes


# ---- production settings ----
def load_auth_with(monkeypatch, **env):
    for name in ("SUDORANK_ENV", "SUDORANK_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return importlib.reload(sys.modules["app.auth"])


def test_production_refuses_a_missing_or_short_key(monkeypatch):
    try:
        for env in ({"SUDORANK_ENV": "production"}, {"SUDORANK_ENV": "production", "SUDORANK_SECRET_KEY": "short"}):
            with pytest.raises(RuntimeError, match="SUDORANK_SECRET_KEY"):
                load_auth_with(monkeypatch, **env)
    finally:
        load_auth_with(monkeypatch)  # put the normal settings back for the other tests


def test_production_accepts_a_proper_key_and_development_needs_none(monkeypatch):
    try:
        assert load_auth_with(monkeypatch, SUDORANK_ENV="production", SUDORANK_SECRET_KEY="k" * 40).SECRET_KEY == "k" * 40
        assert load_auth_with(monkeypatch).SECRET_KEY == "dev-secret-change-me"
    finally:
        load_auth_with(monkeypatch)


# ---- database trouble ----
def test_a_database_outage_gets_a_clear_503(client, monkeypatch):
    def down(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, ConnectionError("server closed the connection"))

    monkeypatch.setattr("sqlalchemy.orm.Session.execute", down)
    reply = client.get("/api/leaderboard/alltime")
    assert reply.status_code == 503
    assert reply.headers["retry-after"] == "5"
    assert "try again" in reply.json()["detail"].lower()
    assert "server closed" not in reply.text  # internals stay out of the reply


def test_startup_waits_for_a_database_that_is_still_starting():
    attempts = []

    class Metadata:
        def create_all(self, bind):
            attempts.append(1)
            if len(attempts) < 3:
                raise OperationalError("connect", {}, ConnectionError("not ready"))

    pauses = []
    database.create_tables_when_ready(Metadata(), wait_seconds=30, pause=pauses.append)
    assert len(attempts) == 3 and pauses == [2, 2]


def test_startup_gives_up_with_a_clear_message():
    class Metadata:
        def create_all(self, bind):
            raise OperationalError("connect", {}, ConnectionError("refused"))

    now = [0.0]
    with pytest.raises(RuntimeError, match="SUDORANK_DATABASE_URL"):
        database.create_tables_when_ready(Metadata(), wait_seconds=5, pause=lambda s: now.__setitem__(0, now[0] + s), clock=lambda: now[0])

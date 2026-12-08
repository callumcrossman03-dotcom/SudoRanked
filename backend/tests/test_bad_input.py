"""Regression tests for problems found by invalid-input testing in Sprint 7."""

import datetime

import pytest

from app import models
from app.database import SessionLocal


def register(client, username, password="secret-pass"):
    return client.post("/api/auth/register", json={"username": username, "password": password})


def login(client, username, password="secret-pass"):
    return client.post("/api/auth/login", data={"username": username, "password": password})


@pytest.mark.parametrize(
    "username",
    [
        "\u200b\u200b\u200b",  # invisible characters only
        "maya\u200b",  # looks exactly like "maya"
        "ana  lee",  # a doubled space looks like one on screen
        "abc\ndef",
        "\u00c9mile",  # the database cannot compare accented capitals
        "ab",
        "x" * 33,
    ],
)
def test_usernames_that_could_mislead_are_refused(client, username):
    response = register(client, username)
    assert response.status_code == 422
    assert "Usernames are 3 to 32 characters" in response.json()["detail"][0]["msg"]


@pytest.mark.parametrize("username", ["maya", "Ana Lee", "j.doe-99", "under_score"])
def test_ordinary_usernames_are_accepted(client, username):
    assert register(client, username).status_code == 201


@pytest.mark.parametrize(
    "body",
    [
        b'{"username":"bad\\ud800name","password":"secret-pass"}',
        b'{"username":"surrogate","password":"secret\\ud800pass"}',
    ],
)
def test_malformed_text_is_rejected_not_crashed_on(client, body):
    response = client.post("/api/auth/register", content=body, headers={"Content-Type": "application/json"})
    assert response.status_code == 422


def test_malformed_current_password_is_just_wrong(client, register_user):
    headers = register_user("maya")
    response = client.post(
        "/api/auth/password",
        content=b'{"current_password":"\\ud800","new_password":"another-pass"}',
        headers={"Content-Type": "application/json", **headers},
    )
    assert response.status_code == 400


def test_error_replies_do_not_repeat_the_password(client):
    response = register(client, "maya", "pw123")
    assert response.status_code == 422
    assert "pw123" not in response.text


def test_login_ignores_capitals(client):
    register(client, "maya")
    assert login(client, "Maya").status_code == 200
    assert login(client, "MAYA", "wrong-pass").status_code == 401


def test_login_does_not_guess_between_older_names_differing_in_capitals(client):
    """Accounts made before sign-up compared capitals keep their exact names."""
    register(client, "maya")
    with SessionLocal() as db:
        older = db.query(models.User).one()
        db.add(models.User(username="Maya", hashed_password=older.hashed_password))
        db.commit()

    assert login(client, "maya").status_code == 200
    assert login(client, "Maya").status_code == 200
    assert login(client, "MAYA").status_code == 401


@pytest.mark.parametrize("practice_id", ["1000000000000000000000000000000", "-1", "0"])
def test_impossible_practice_numbers_are_rejected(client, register_user, practice_id):
    headers = register_user("maya")
    response = client.post(f"/api/practice/{practice_id}/check", json={"grid": [0] * 81}, headers=headers)
    assert response.status_code == 422


def test_running_time_comes_from_the_server(client, register_user):
    headers = register_user("maya")
    assert client.get("/api/puzzle/daily", headers=headers).json()["running_seconds"] is None

    client.post("/api/puzzle/daily/start", headers=headers)
    with SessionLocal() as db:
        db.query(models.DailyAttempt).one().started_at -= datetime.timedelta(seconds=90)
        db.commit()

    assert 90 <= client.get("/api/puzzle/daily", headers=headers).json()["running_seconds"] < 100

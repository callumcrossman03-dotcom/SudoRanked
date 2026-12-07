"""Regression tests for inputs and timing that used to crash the server."""
import json

import pytest

from app import models, services, sudoku
from app.database import SessionLocal


def test_multibyte_password_over_the_limit_is_rejected_cleanly(client):
    # 50 characters, but 100 bytes -- this used to be a 500.
    resp = client.post("/api/auth/register", json={"username": "amy", "password": "\u00e9" * 50})
    assert resp.status_code == 422


def test_login_with_an_overlong_password_is_just_wrong(client, register_user):
    register_user("ben")
    resp = client.post("/api/auth/login", data={"username": "ben", "password": "x" * 100})
    assert resp.status_code == 401


def test_losing_the_race_to_create_todays_puzzle_uses_the_winners(client, register_user, monkeypatch):
    headers = register_user("ben")
    real_generate = sudoku.generate_puzzle
    winner_grid, winner_solution = real_generate("medium")

    def generate_while_someone_else_saves(difficulty="medium"):
        other = SessionLocal()
        other.add(models.DailyPuzzle(
            puzzle_date=services.utc_today(),
            puzzle_json=json.dumps(winner_grid),
            solution_json=json.dumps(winner_solution),
        ))
        other.commit()
        other.close()
        return real_generate(difficulty)

    monkeypatch.setattr(sudoku, "generate_puzzle", generate_while_someone_else_saves)
    resp = client.post("/api/puzzle/daily/start", headers=headers)
    assert resp.status_code == 200
    assert resp.json()["grid"] == winner_grid


@pytest.mark.parametrize("grid", [[99] * 81, [-1] * 81, [1] * 80])
def test_impossible_grids_are_rejected(client, register_user, grid):
    headers = register_user("ben")
    client.post("/api/puzzle/daily/start", headers=headers)
    resp = client.post("/api/puzzle/daily/submit", json={"grid": grid}, headers=headers)
    assert resp.status_code == 422

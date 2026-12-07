import pytest

from app import sudoku


@pytest.fixture()
def player(client, register_user):
    """A logged-in client: practice mode is only for signed-in players."""
    client.headers.update(register_user("alice"))
    return client


def _new(player, difficulty="easy"):
    return player.post("/api/practice/new", params={"difficulty": difficulty}).json()


def _check(player, puzzle_id, grid):
    return player.post(f"/api/practice/{puzzle_id}/check", json={"grid": grid})


def test_practice_requires_login(client):
    assert client.post("/api/practice/new").status_code == 401
    assert client.post("/api/practice/1/check", json={"grid": [0] * 81}).status_code == 401


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_new_puzzle_respects_requested_difficulty(player, difficulty):
    puzzle = _new(player, difficulty)
    assert puzzle["difficulty"] == difficulty
    assert sum(1 for v in puzzle["grid"] if v) == sudoku.DIFFICULTY_CLUES[difficulty]


@pytest.mark.parametrize("params", [{}, {"difficulty": "extreme"}])
def test_missing_or_unknown_difficulty_means_medium(player, params):
    assert player.post("/api/practice/new", params=params).json()["difficulty"] == "medium"


def test_correct_solution(player):
    puzzle = _new(player)
    body = _check(player, puzzle["id"], sudoku.solve(puzzle["grid"])).json()
    assert body == {"is_correct": True, "incorrect_cells": [], "empty_cells": 0}


def test_wrong_cell_is_listed(player):
    puzzle = _new(player)
    wrong = sudoku.solve(puzzle["grid"])
    wrong[0] = wrong[0] % 9 + 1  # guaranteed to differ
    body = _check(player, puzzle["id"], wrong).json()
    assert body["is_correct"] is False
    assert body["incorrect_cells"] == [0]


def test_blank_cells_are_unfinished_not_wrong(player):
    puzzle = _new(player)
    body = _check(player, puzzle["id"], puzzle["grid"]).json()
    assert body["is_correct"] is False
    assert body["incorrect_cells"] == []
    assert body["empty_cells"] == puzzle["grid"].count(0)


def test_unknown_puzzle_is_404(player):
    assert _check(player, 999999, [0] * 81).status_code == 404


def test_wrong_length_grid_is_rejected(player):
    assert _check(player, _new(player)["id"], [1, 2, 3]).status_code == 422

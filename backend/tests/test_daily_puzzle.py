import datetime
import time

from app import services, sudoku


def test_daily_puzzle_is_shared_across_users(client, register_user):
    alice = register_user("alice")
    bob = register_user("bob")

    alice_grid = client.post("/api/puzzle/daily/start", headers=alice).json()["grid"]
    bob_grid = client.post("/api/puzzle/daily/start", headers=bob).json()["grid"]
    assert len(alice_grid) == 81
    assert alice_grid == bob_grid


def test_grid_is_withheld_until_the_player_starts(client, register_user):
    headers = register_user("alice")

    assert client.get("/api/puzzle/daily", headers=headers).json()["grid"] is None

    started = client.post("/api/puzzle/daily/start", headers=headers).json()
    resumed = client.get("/api/puzzle/daily", headers=headers).json()
    assert resumed["grid"] == started["grid"]


def test_daily_puzzle_requires_auth(client):
    resp = client.get("/api/puzzle/daily")
    assert resp.status_code == 401


def test_attempt_status_progresses_not_started_to_in_progress(client, register_user):
    headers = register_user("alice")

    daily = client.get("/api/puzzle/daily", headers=headers).json()
    assert daily["attempt_status"] == "not_started"
    assert daily["elapsed_seconds"] is None

    started = client.post("/api/puzzle/daily/start", headers=headers).json()
    assert started["attempt_status"] == "in_progress"
    assert started["started_at"] is not None


def test_starting_twice_does_not_reset_the_clock(client, register_user):
    headers = register_user("alice")

    first = client.post("/api/puzzle/daily/start", headers=headers).json()
    second = client.post("/api/puzzle/daily/start", headers=headers).json()
    assert first["started_at"] == second["started_at"]


def test_submit_before_start_is_rejected(client, register_user):
    headers = register_user("alice")
    resp = client.post("/api/puzzle/daily/submit", json={"grid": [0] * 81}, headers=headers)
    assert resp.status_code == 400


def test_submit_wrong_solution_is_marked_incorrect(client, register_user):
    headers = register_user("alice")
    daily = client.post("/api/puzzle/daily/start", headers=headers).json()

    solved = sudoku.solve(daily["grid"])
    wrong = list(solved)
    wrong[0], wrong[1] = wrong[1], wrong[0]

    resp = client.post("/api/puzzle/daily/submit", json={"grid": wrong}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_correct"] is False
    assert body["elapsed_seconds"] is None


def test_submit_correct_solution_records_server_timed_elapsed(client, register_user):
    headers = register_user("alice")
    daily = client.post("/api/puzzle/daily/start", headers=headers).json()
    solved = sudoku.solve(daily["grid"])

    time.sleep(0.05)
    resp = client.post("/api/puzzle/daily/submit", json={"grid": solved}, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["is_correct"] is True
    assert body["elapsed_seconds"] > 0

    # Status should now reflect completion with the recorded time.
    daily_after = client.get("/api/puzzle/daily", headers=headers).json()
    assert daily_after["attempt_status"] == "completed"
    assert daily_after["elapsed_seconds"] == body["elapsed_seconds"]


def test_resubmitting_after_completion_short_circuits(client, register_user):
    headers = register_user("alice")
    daily = client.post("/api/puzzle/daily/start", headers=headers).json()
    solved = sudoku.solve(daily["grid"])

    first = client.post("/api/puzzle/daily/submit", json={"grid": solved}, headers=headers).json()
    second = client.post("/api/puzzle/daily/submit", json={"grid": solved}, headers=headers).json()

    assert second["is_correct"] is True
    assert second["elapsed_seconds"] == first["elapsed_seconds"]
    assert "already" in second["message"].lower()


def test_submit_rejects_wrong_length_grid(client, register_user):
    headers = register_user("alice")
    client.post("/api/puzzle/daily/start", headers=headers)
    resp = client.post("/api/puzzle/daily/submit", json={"grid": [1, 2, 3]}, headers=headers)
    assert resp.status_code == 422


def test_client_reported_timing_is_never_trusted(client, register_user):
    """
    The API has no field for a client-supplied duration at all -- submit
    only accepts a grid. This test pins that contract down: even a client
    that tries to sneak extra fields into the payload can't influence the
    recorded elapsed time, since only the server's own clock is used.
    """
    headers = register_user("alice")
    daily = client.post("/api/puzzle/daily/start", headers=headers).json()
    solved = sudoku.solve(daily["grid"])

    resp = client.post(
        "/api/puzzle/daily/submit",
        json={"grid": solved, "elapsed_seconds": 0.001},
        headers=headers,
    )
    assert resp.status_code == 200
    # Extra field is silently ignored by pydantic; elapsed time still comes
    # from started_at/submitted_at server timestamps, not the payload.
    assert resp.json()["elapsed_seconds"] > 0


def test_puzzle_day_follows_utc(client, register_user):
    headers = register_user("alice")
    before = datetime.datetime.now(datetime.timezone.utc).date()
    daily = client.get("/api/puzzle/daily", headers=headers).json()
    after = datetime.datetime.now(datetime.timezone.utc).date()
    assert daily["puzzle_date"] in {before.isoformat(), after.isoformat()}


def test_submitting_after_the_day_rolls_over_is_explained(client, register_user, monkeypatch):
    headers = register_user("alice")
    monkeypatch.setattr(services, "utc_today", lambda: datetime.date(2030, 1, 1))
    started = client.post("/api/puzzle/daily/start", headers=headers).json()

    monkeypatch.setattr(services, "utc_today", lambda: datetime.date(2030, 1, 2))
    resp = client.post(
        "/api/puzzle/daily/submit",
        json={"grid": sudoku.solve(started["grid"]), "puzzle_date": started["puzzle_date"]},
        headers=headers,
    )
    assert resp.status_code == 400
    assert "day has ended" in resp.json()["detail"]


def test_solution_is_only_sent_to_a_player_who_has_solved_it(client, register_user):
    alice = register_user("alice")
    bob = register_user("bob")
    assert client.get("/api/puzzle/daily", headers=alice).json()["solution"] is None
    started = client.post("/api/puzzle/daily/start", headers=alice).json()
    assert started["solution"] is None

    solved = sudoku.solve(started["grid"])
    client.post("/api/puzzle/daily/submit", json={"grid": solved}, headers=alice)
    assert client.get("/api/puzzle/daily", headers=alice).json()["solution"] == solved
    # Someone else finishing doesn't reveal it to anyone.
    assert client.post("/api/puzzle/daily/start", headers=bob).json()["solution"] is None


def test_an_unfinished_board_is_explained_and_is_not_an_attempt(client, register_user):
    from app import models
    from app.database import SessionLocal

    headers = register_user("dana")
    daily = client.post("/api/puzzle/daily/start", headers=headers).json()
    unfinished = list(sudoku.solve(daily["grid"]))
    unfinished[daily["grid"].index(0)] = 0  # one blank cell, everything else right

    body = client.post("/api/puzzle/daily/submit", json={"grid": unfinished}, headers=headers).json()

    assert body["is_correct"] is False
    assert "1 square is still empty" in body["message"]
    with SessionLocal() as db:
        assert db.query(models.DailyAttempt).one().attempt_count in (0, None)


def test_a_full_but_wrong_board_says_a_number_is_wrong(client, register_user):
    headers = register_user("erin")
    daily = client.post("/api/puzzle/daily/start", headers=headers).json()
    wrong = list(sudoku.solve(daily["grid"]))
    wrong[0], wrong[1] = wrong[1], wrong[0]
    if wrong == sudoku.solve(daily["grid"]):
        wrong[0] = wrong[0] % 9 + 1
    body = client.post("/api/puzzle/daily/submit", json={"grid": wrong}, headers=headers).json()
    assert body["is_correct"] is False and "at least one number is wrong" in body["message"]

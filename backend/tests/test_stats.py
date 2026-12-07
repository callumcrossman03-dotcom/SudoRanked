import datetime

from app import services, sudoku

DAY = datetime.date(2030, 3, 10)


def _play(client, headers, monkeypatch, day):
    monkeypatch.setattr(services, "utc_today", lambda: day)
    grid = client.post("/api/puzzle/daily/start", headers=headers).json()["grid"]
    resp = client.post("/api/puzzle/daily/submit", json={"grid": sudoku.solve(grid)}, headers=headers)
    assert resp.json()["is_correct"] is True


def _stats(client, headers, monkeypatch, today):
    monkeypatch.setattr(services, "utc_today", lambda: today)
    resp = client.get("/api/stats/me", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_stats_require_auth(client):
    assert client.get("/api/stats/me").status_code == 401


def test_stats_for_a_new_player_are_empty(client, register_user, monkeypatch):
    stats = _stats(client, register_user("alice"), monkeypatch, DAY)
    assert stats["days_played"] == 0
    assert stats["total_points"] == 0
    assert stats["best_seconds"] is None
    assert stats["current_streak"] == 0
    assert stats["today"] is None
    assert stats["history"] == []


def test_unfinished_attempts_do_not_count(client, register_user, monkeypatch):
    headers = register_user("alice")
    monkeypatch.setattr(services, "utc_today", lambda: DAY)
    client.post("/api/puzzle/daily/start", headers=headers)
    assert _stats(client, headers, monkeypatch, DAY)["days_played"] == 0


def test_history_is_newest_first_with_totals_and_todays_rank(client, register_user, monkeypatch):
    alice = register_user("alice")
    bob = register_user("bob")
    yesterday = DAY - datetime.timedelta(days=1)

    _play(client, alice, monkeypatch, yesterday)
    _play(client, bob, monkeypatch, DAY)
    _play(client, alice, monkeypatch, DAY)

    stats = _stats(client, alice, monkeypatch, DAY)
    assert [e["puzzle_date"] for e in stats["history"]] == [DAY.isoformat(), yesterday.isoformat()]
    assert stats["days_played"] == 2
    assert stats["today"]["finishers"] == 2
    assert stats["today"] == stats["history"][0]
    assert stats["total_points"] == sum(e["points"] for e in stats["history"])
    assert stats["best_seconds"] == min(e["elapsed_seconds"] for e in stats["history"])

    # The totals must agree with the all-time leaderboard.
    board = client.get("/api/leaderboard/alltime").json()
    alice_row = next(row for row in board if row["username"] == "alice")
    assert alice_row["total_points"] == stats["total_points"]


def test_streak_survives_until_a_day_is_missed():
    days = [DAY - datetime.timedelta(days=n) for n in (6, 5, 4, 1, 0)]
    assert services.streaks(days, DAY) == (2, 3)
    # Next day, not yet played: still alive.
    assert services.streaks(days, DAY + datetime.timedelta(days=1)) == (2, 3)
    # A full day missed: broken, but the record stands.
    assert services.streaks(days, DAY + datetime.timedelta(days=2)) == (0, 3)
    assert services.streaks([], DAY) == (0, 0)

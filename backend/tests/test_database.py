"""The database connection: choosing a database, the health check, and moving data to PostgreSQL."""

import os

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app import auth, main, models
from app.copy_data import TABLES, copy_data
from app.database import IS_SQLITE, SessionLocal, engine, normalise_url


@pytest.mark.parametrize(
    "given, expected",
    [
        ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("postgresql://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"),
        ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
        ("sqlite:///./sudorank.db", "sqlite:///./sudorank.db"),
    ],
)
def test_hosting_style_database_addresses_are_understood(given, expected):
    assert normalise_url(given) == expected


def test_health_check_reports_the_database(client):
    reply = client.get("/api/health")
    assert reply.status_code == 200
    assert reply.json() == {"status": "ok", "database": engine.dialect.name}


def test_health_check_says_so_when_the_database_is_down(client, monkeypatch):
    def refuse():
        raise ConnectionError("database is down")

    monkeypatch.setattr(main.engine, "connect", refuse)
    reply = client.get("/api/health")
    assert reply.status_code == 503
    assert reply.json()["status"] == "unavailable"


def populated_source(path):
    """A small SQLite database shaped like a real one: players, a solved day, a practice puzzle."""
    source = create_engine(f"sqlite:///{path}")
    models.Base.metadata.create_all(bind=source)
    with sessionmaker(bind=source)() as db:
        maya = models.User(username="maya", hashed_password=auth.hash_password("secret-pass"))
        theo = models.User(username="theo", hashed_password=auth.hash_password("secret-pass"))
        puzzle = models.DailyPuzzle(puzzle_date=models.utcnow().date(), puzzle_json="[0]", solution_json="[1]")
        db.add_all([maya, theo, puzzle])
        db.flush()
        db.add(models.DailyAttempt(user_id=maya.id, daily_puzzle_id=puzzle.id, started_at=models.utcnow(),
                                   submitted_at=models.utcnow(), elapsed_seconds=90.5, is_correct=True))
        db.add(models.PracticePuzzle(puzzle_json="[0]", solution_json="[1]", difficulty="easy"))
        db.commit()
    return source


def test_copying_a_database_keeps_every_row(tmp_path):
    source = populated_source(tmp_path / "old.db")
    models.Base.metadata.drop_all(bind=engine)  # start from an empty destination

    copied = copy_data(source, engine)

    assert copied == {"users": 2, "daily_puzzles": 1, "daily_attempts": 1, "practice_puzzles": 1}
    with SessionLocal() as db:
        assert db.query(models.User).count() == 2
        attempt = db.query(models.DailyAttempt).one()
        assert (attempt.elapsed_seconds, attempt.is_correct) == (90.5, True)
        assert auth.verify_password("secret-pass", db.query(models.User).first().hashed_password)


def test_copying_refuses_a_destination_that_already_has_data(tmp_path, register_user):
    register_user("existing")
    source = populated_source(tmp_path / "old.db")
    with pytest.raises(RuntimeError, match="already has rows"):
        copy_data(source, engine)
    with SessionLocal() as db:
        assert db.query(models.User).count() == 1  # nothing was added


@pytest.mark.skipif(IS_SQLITE, reason="SQLite does not check links between tables unless told to")
def test_a_failed_copy_leaves_nothing_behind(tmp_path):
    source = populated_source(tmp_path / "old.db")
    with source.begin() as connection:  # a row that refers to a player who does not exist
        connection.execute(models.DailyAttempt.__table__.insert().values(user_id=999, daily_puzzle_id=1, is_correct=False))
    models.Base.metadata.drop_all(bind=engine)

    with pytest.raises(Exception):
        copy_data(source, engine)

    models.Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        assert [db.scalar(select(func.count()).select_from(t)) for t in TABLES] == [0, 0, 0, 0]


@pytest.mark.skipif(IS_SQLITE, reason="PostgreSQL's id counters only exist in PostgreSQL")
def test_new_rows_after_copying_get_fresh_ids(tmp_path, client):
    source = populated_source(tmp_path / "old.db")
    models.Base.metadata.drop_all(bind=engine)
    copy_data(source, engine)

    reply = client.post("/api/auth/register", json={"username": "newcomer", "password": "secret-pass"})

    assert reply.status_code == 201
    assert reply.json()["id"] == 3

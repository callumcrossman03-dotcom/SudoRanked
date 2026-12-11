import logging
import os
import time

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

# SQLite is the default, so nothing needs installing to run on your own computer.
# Set SUDORANK_DATABASE_URL to use PostgreSQL when hosting it (see the README).
# The test suite points this at an isolated database (backend/tests/conftest.py).
DEFAULT_DATABASE_URL = "sqlite:///./sudorank.db"


def normalise_url(url: str) -> str:
    """
    Hosting services hand out postgres:// or postgresql:// addresses without
    saying which Python driver to use, so name the one this project installs.
    """
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


SQLALCHEMY_DATABASE_URL = normalise_url(os.environ.get("SUDORANK_DATABASE_URL", DEFAULT_DATABASE_URL))
IS_SQLITE = SQLALCHEMY_DATABASE_URL.startswith("sqlite")

engine_kwargs = {}
if IS_SQLITE:
    engine_kwargs["connect_args"] = {"check_same_thread": False}
    if SQLALCHEMY_DATABASE_URL == "sqlite:///:memory:":
        # A plain in-memory sqlite db is per-connection -- without a shared
        # StaticPool, each new session would see a blank database.
        engine_kwargs["poolclass"] = StaticPool
else:
    # Check a pooled connection is still alive before using it, so a database
    # restart costs one retry instead of a failed request.
    engine_kwargs["pool_pre_ping"] = True

engine = create_engine(SQLALCHEMY_DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def create_tables_when_ready(metadata, wait_seconds=None, pause=time.sleep, clock=time.monotonic) -> None:
    """
    Create the tables, waiting for the database if it is still starting up (on a
    host the app and database often start together). Gives up with a clear
    message after SUDORANK_DB_WAIT_SECONDS (default 30).
    """
    if wait_seconds is None:
        wait_seconds = float(os.environ.get("SUDORANK_DB_WAIT_SECONDS", "30"))
    give_up_at = clock() + wait_seconds
    while True:
        try:
            metadata.create_all(bind=engine)
            return
        except OperationalError as problem:
            if clock() >= give_up_at:
                raise RuntimeError(
                    f"Could not reach the {database_name()} database after {wait_seconds:.0f} seconds. "
                    "Check SUDORANK_DATABASE_URL and that the database is running."
                ) from problem
            logging.getLogger("uvicorn.error").warning("Database not ready yet; trying again in 2 seconds.")
            pause(2)


def database_name() -> str:
    """'sqlite' or 'postgresql', for the health check and logs."""
    return engine.dialect.name


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

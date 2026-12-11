import os

from sqlalchemy import create_engine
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


def database_name() -> str:
    """'sqlite' or 'postgresql', for the health check and logs."""
    return engine.dialect.name


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

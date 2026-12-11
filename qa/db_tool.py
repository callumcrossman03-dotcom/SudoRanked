"""
Helper for the QA scripts: prepare and read the throwaway database they use.

    python db_tool.py reset      empty the database and create the tables
    python db_tool.py solution   print today's puzzle solution as JSON

The database is SUDORANK_QA_DATABASE_URL (default: a temporary SQLite file). It is
erased by "reset", so anything but SQLite must have "test" or "qa" in its name.
"""
import json
import os
import sys
import tempfile

BACKEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")


def database_url() -> str:
    url = os.environ.get("SUDORANK_QA_DATABASE_URL")
    if not url:
        url = f"sqlite:///{os.path.join(tempfile.gettempdir(), 'sudorank-qa.db')}"
    name = url.rsplit("/", 1)[-1].lower()
    if not url.startswith("sqlite") and "test" not in name and "qa" not in name:
        sys.exit("Refusing to use that database: for the QA scripts its name must contain 'test' or 'qa'.")
    return url


def open_database():
    os.environ["SUDORANK_DATABASE_URL"] = database_url()
    sys.path.insert(0, BACKEND)
    sys.dont_write_bytecode = True
    from app import models
    from app.database import SessionLocal, engine
    return models, SessionLocal, engine


if __name__ == "__main__":
    models, SessionLocal, engine = open_database()
    if sys.argv[1:] == ["reset"]:
        models.Base.metadata.drop_all(bind=engine)
        models.Base.metadata.create_all(bind=engine)
    elif sys.argv[1:] == ["solution"]:
        with SessionLocal() as db:
            latest = db.query(models.DailyPuzzle).order_by(models.DailyPuzzle.puzzle_date.desc()).first()
            print(latest.solution_json)
    else:
        sys.exit(__doc__)

"""
Copy an existing SQLite database into the configured database (PostgreSQL).

    SUDORANK_DATABASE_URL=postgresql://user:pass@host/dbname \
        python -m app.copy_data path/to/sudorank.db

Everything is copied in one transaction, so it either all arrives or none does.
It refuses to run if the destination already holds data, so it cannot merge two
databases by accident. The SQLite file is only read.
"""

import os
import sys

from sqlalchemy import create_engine, func, select, text

from . import models

# Parents before the tables that refer to them.
TABLES = [
    models.User.__table__,
    models.DailyPuzzle.__table__,
    models.DailyAttempt.__table__,
    models.PracticePuzzle.__table__,
]


def copy_data(source_engine, destination_engine) -> dict:
    """Copy every row, keeping ids, and return how many rows each table received."""
    models.Base.metadata.create_all(bind=destination_engine)
    copied = {}
    with source_engine.connect() as source, destination_engine.begin() as destination:
        for table in TABLES:
            if destination.execute(select(func.count()).select_from(table)).scalar():
                raise RuntimeError(f"The destination already has rows in '{table.name}'; not copying into it.")
        for table in TABLES:
            rows = [dict(row._mapping) for row in source.execute(select(table))]
            if rows:
                destination.execute(table.insert(), rows)
            copied[table.name] = len(rows)
        if destination.dialect.name == "postgresql":
            # Rows were inserted with their old ids, so tell PostgreSQL's counters to
            # carry on after the highest one; otherwise the next sign-up would clash.
            for table in TABLES:
                destination.execute(
                    text(
                        f"SELECT setval(pg_get_serial_sequence('{table.name}', 'id'), "
                        f"COALESCE((SELECT MAX(id) FROM {table.name}), 0) + 1, false)"
                    )
                )
    return copied


def main(argv) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    source_path = argv[1]
    if not os.path.isfile(source_path):
        print(f"No SQLite file at {source_path}")
        return 1

    from .database import IS_SQLITE, engine  # reads SUDORANK_DATABASE_URL

    if IS_SQLITE:
        print("SUDORANK_DATABASE_URL is not set to a PostgreSQL database, so there is nowhere to copy to.")
        return 1
    try:
        copied = copy_data(create_engine(f"sqlite:///{source_path}"), engine)
    except RuntimeError as problem:
        print(problem)
        return 1
    for name, count in copied.items():
        print(f"{name}: {count} rows copied")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

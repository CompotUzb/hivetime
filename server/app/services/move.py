"""One-time move of a server's data from its SQLite file into Postgres (Q60)."""

import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, Integer, create_engine, func, insert, select, text

from app.db import Base

SERVER_DIR = Path(__file__).parents[2]


class CannotMove(Exception):
    """The move was refused before anything was copied; the message says why."""


def move_to_postgres(sqlite_file: Path, target: Engine) -> dict[str, int]:
    """Copy every table of a SQLite file into an empty Postgres, all or nothing.

    Args:
        sqlite_file: The old database, opened read-only.
        target: The server's Postgres. Its tables are created first.

    Returns:
        The number of rows copied per table.

    Raises:
        CannotMove: If the file is missing or from another version, Postgres already has data, or a copy differs.
    """
    if target.dialect.name != "postgresql":
        raise CannotMove("DATABASE_URL must point at the Postgres to fill.")
    if not sqlite_file.is_file():
        raise CannotMove(f"There is no file {sqlite_file}.")
    alembic = Config(SERVER_DIR / "alembic.ini")
    alembic.set_main_option("script_location", str(SERVER_DIR / "alembic"))
    command.upgrade(alembic, "head")
    source = create_engine(
        "sqlite://", creator=lambda: sqlite3.connect(f"{sqlite_file.resolve().as_uri()}?mode=ro", uri=True)
    )
    copied = {}
    with source.connect() as old, target.begin() as new:
        version = old.scalar(text("SELECT version_num FROM alembic_version"))
        if version != ScriptDirectory.from_config(alembic).get_current_head():
            raise CannotMove(f"{sqlite_file} is from another version. Run alembic upgrade head on it first.")
        tables = Base.metadata.sorted_tables
        if any(new.execute(select(table).limit(1)).first() for table in tables):
            raise CannotMove("This Postgres already has data.")
        for table in tables:
            query = select(table).order_by(*table.primary_key)
            rows = old.execute(query).all()
            if rows:
                new.execute(insert(table), [row._asdict() for row in rows])
            if new.execute(query).all() != rows:
                raise CannotMove(f"The copy of {table.name} differs from the file.")
            copied[table.name] = len(rows)
            [key] = table.primary_key
            if isinstance(key.type, Integer) and rows:
                # The ids came with the rows, so the sequence still stands at 1.
                new.execute(select(func.setval(func.pg_get_serial_sequence(table.name, key.name), rows[-1][0])))
    return copied

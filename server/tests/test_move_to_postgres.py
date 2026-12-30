"""Tests for move-to-postgres, which copies a server's SQLite file into its Postgres (Q60)."""

import os

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session
from test_migrations import run_alembic

from app import cli, db
from app.db import Base
from app.models import Organization

POSTGRES = os.environ.get("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not POSTGRES.startswith("postgresql"), reason="needs TEST_DATABASE_URL on Postgres")

# Ids with gaps, a deleted entry, both roles, null and non-null columns, and microseconds.
ROWS = """
INSERT INTO organizations VALUES (3, 'Hive');
INSERT INTO users (id, email, password_hash, role, organization_id, removed_at) VALUES
    (2, 'ada@example.com', 'x', 'OWNER', 3, NULL), (9, 'bob@example.com', 'x', 'MEMBER', 3, '2026-12-09 10:00:00.123456');
INSERT INTO tokens (token_hash, user_id, created_at) VALUES ('abc', 2, '2026-12-08 09:00:00');
INSERT INTO projects (id, organization_id, name, archived) VALUES (4, 3, 'Sayt "yangi" 🐝', 1);
INSERT INTO tasks (id, project_id, name, archived, description, created_at, updated_at) VALUES
    (7, 4, 'Design', 0, NULL, '2026-12-08 09:00:00.000001', '2026-12-08 09:00:00');
INSERT INTO time_entries (id, client_id, user_id, task_id, started_at, stopped_at, deleted_at, activity_known) VALUES
    (11, '1477ae5ffdad4f5c9212883e7c5f1b28', 2, 7, '2026-12-08 09:00:00', '2026-12-08 10:00:00', NULL, 1),
    (15, '8b93de326f2346d59f8f355ee4bc2e50', 9, 7, '2026-12-08 11:00:00', '2026-12-08 12:00:00', '2026-12-09 08:00:00', 0);
INSERT INTO activity_blocks (id, entry_id, block_start, active_seconds) VALUES (5, 11, '2026-12-08 09:10:00', 321);
INSERT INTO time_entry_changes VALUES
    (6, 15, 2, 'DELETE', '2026-12-08 11:00:00', '2026-12-08 12:00:00', NULL, NULL, 'wrong task', '2026-12-09 08:00:00');
INSERT INTO screenshots (id, client_id, user_id, entry_id, taken_at, file_name) VALUES
    (8, '0cb8532c6f2346d59f8f355ee4bc2e50', 2, 11, '2026-12-08 09:12:00', NULL);
"""


@pytest.fixture
def sqlite_file(tmp_path):
    """Make a migrated SQLite file with rows in every table.

    Args:
        tmp_path: Directory of this test.

    Returns:
        The path of the file.
    """
    path = tmp_path / "hivetime.db"
    assert run_alembic(path, "upgrade", "head").returncode == 0
    with create_engine(f"sqlite:///{path}").begin() as connection:
        for statement in ROWS.split(";\n"):
            if statement.strip():
                connection.execute(text(statement.replace(":", "\\:")))
    return path


@pytest.fixture
def postgres(monkeypatch):
    """Point the command at an empty Postgres, without even the tables.

    Args:
        monkeypatch: Replaces the server's engine.

    Returns:
        The engine of that database.
    """
    engine = create_engine(POSTGRES)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    # Alembic's env.py reads it from app.db.
    monkeypatch.setattr(db, "engine", engine)
    monkeypatch.setattr(cli, "engine", engine)
    yield engine
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()


def rows(engine):
    with engine.connect() as connection:
        return {
            table.name: connection.execute(select(table).order_by(*table.primary_key)).all()
            for table in Base.metadata.sorted_tables
        }


def move(path):
    return cli.main(["move-to-postgres", "--from", str(path)])


def test_every_row_arrives_unchanged_and_the_file_is_not_touched(sqlite_file, postgres, capsys):
    before = sqlite_file.read_bytes()

    assert move(sqlite_file) == 0

    copied = rows(postgres)
    assert copied == rows(create_engine(f"sqlite:///{sqlite_file}"))
    # A table added later must get a row here too.
    assert all(copied.values())
    assert sqlite_file.read_bytes() == before
    assert "time_entries: 2" in capsys.readouterr().out


def test_new_rows_get_ids_after_the_copied_ones(sqlite_file, postgres):
    assert move(sqlite_file) == 0

    with Session(postgres) as session:
        added = Organization(name="Next")
        session.add(added)
        session.commit()
        assert added.id == 4


def test_a_postgres_that_already_has_data_is_refused(sqlite_file, postgres, capsys):
    assert move(sqlite_file) == 0
    before = rows(postgres)

    assert move(sqlite_file) == 1

    assert "already has data" in capsys.readouterr().err
    assert rows(postgres) == before


def test_a_file_from_an_older_version_is_refused(sqlite_file, postgres, capsys):
    assert run_alembic(sqlite_file, "downgrade", "-1").returncode == 0

    assert move(sqlite_file) == 1

    assert "alembic upgrade head" in capsys.readouterr().err
    assert not any(rows(postgres).values())


def test_a_row_postgres_refuses_leaves_nothing_behind(sqlite_file, postgres, capsys):
    # SQLite does not enforce foreign keys, so such a row can exist.
    with create_engine(f"sqlite:///{sqlite_file}").begin() as connection:
        connection.execute(text("UPDATE screenshots SET entry_id = 999"))

    assert move(sqlite_file) == 1

    assert "Nothing was copied" in capsys.readouterr().err
    assert not any(rows(postgres).values())


def test_a_missing_file_is_refused_and_not_created(tmp_path, postgres, capsys):
    path = tmp_path / "typo.db"

    assert move(path) == 1

    assert "typo.db" in capsys.readouterr().err
    assert not path.exists()


def test_a_server_still_on_sqlite_is_refused(sqlite_file, monkeypatch, capsys):
    monkeypatch.setattr(cli, "engine", create_engine("sqlite://"))

    assert move(sqlite_file) == 1

    assert "DATABASE_URL" in capsys.readouterr().err

import sqlite3

import pytest

import app.database.connection as connection
from app.database.connection import DatabaseUnavailable
from app.models.entities import COLLECTION_KEYS


def reset_connection() -> None:
    connection.close_database_connection()


def test_database_uses_persistent_sqlite_file_and_survives_reopen(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    reset_connection()
    database_path = tmp_path / "routewise.db"
    monkeypatch.setenv("DATABASE_PATH", str(database_path))

    database = connection.get_database()
    database["buses"].insert_one({"bus_id": "BUS-PERSIST", "capacity": 40})
    database["routes"].insert_one({"route_id": "PLAN-PERSIST", "plan_type": "baseline"})
    assert database_path.exists()
    reset_connection()

    reopened = connection.get_database()
    assert reopened["buses"].find_one({"bus_id": "BUS-PERSIST"}) == {
        "bus_id": "BUS-PERSIST",
        "capacity": 40,
    }
    assert reopened["routes"].find_one({"route_id": "PLAN-PERSIST"}) is not None
    reset_connection()


def test_database_creates_all_required_collections(tmp_path) -> None:
    database = connection.SQLiteDatabase(str(tmp_path / "routewise.db"), COLLECTION_KEYS)
    try:
        names = {
            row["name"]
            for row in database.connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert set(COLLECTION_KEYS).issubset(names)
        assert {"buses", "students", "stops", "routes", "schools"}.issubset(names)
    finally:
        database.close()


def test_duplicate_ids_are_rejected_by_sqlite(tmp_path) -> None:
    database = connection.SQLiteDatabase(str(tmp_path / "routewise.db"), COLLECTION_KEYS)
    try:
        database["buses"].insert_one({"bus_id": "BUS-01", "capacity": 40})
        with pytest.raises(sqlite3.IntegrityError):
            database["buses"].insert_one({"bus_id": "BUS-01", "capacity": 30})
    finally:
        database.close()


def test_database_initialization_failure_is_reported(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
) -> None:
    reset_connection()
    occupied_path = tmp_path / "not-a-file"
    occupied_path.mkdir()
    monkeypatch.setenv("DATABASE_PATH", str(occupied_path))
    with pytest.raises(DatabaseUnavailable, match="SQLite database could not be opened"):
        connection.get_database()
    reset_connection()

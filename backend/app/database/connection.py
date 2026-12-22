import logging
from pathlib import Path
from threading import Lock

import sqlite3

from app.config import Settings
from app.models.entities import COLLECTION_KEYS
from app.database.sqlite_store import SQLiteDatabase

logger = logging.getLogger(__name__)
Database = SQLiteDatabase

_database: SQLiteDatabase | None = None
_connection_lock = Lock()


class DatabaseUnavailable(RuntimeError):
    """Raised when the persistent SQLite database cannot be initialized."""


def get_database() -> SQLiteDatabase:
    global _database

    if _database is not None:
        return _database

    with _connection_lock:
        if _database is not None:
            return _database

        config = Settings()
        try:
            database_path = config.resolved_database_path
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
            database = SQLiteDatabase(str(database_path), COLLECTION_KEYS)
        except (OSError, sqlite3.Error) as exc:
            logger.error("SQLite initialization failed (%s).", type(exc).__name__)
            raise DatabaseUnavailable(
                "The local SQLite database could not be opened. Check the backend data directory."
            ) from exc
        _database = database
        return database


def close_database_connection() -> None:
    global _database

    with _connection_lock:
        if _database is not None:
            _database.close()
        _database = None

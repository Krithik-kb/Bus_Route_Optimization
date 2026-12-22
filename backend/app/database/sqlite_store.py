from __future__ import annotations

import json
import sqlite3
from threading import RLock
from typing import Any


def _json_default(value: Any) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _project(document: dict[str, Any], projection: dict[str, int] | None) -> dict[str, Any]:
    if not projection:
        return dict(document)
    included = {key for key, enabled in projection.items() if enabled and key != "_id"}
    excluded = {key for key, enabled in projection.items() if not enabled and key != "_id"}
    if included:
        return {key: value for key, value in document.items() if key in included}
    return {key: value for key, value in document.items() if key not in excluded}


def _matches(document: dict[str, Any], query: dict[str, Any]) -> bool:
    for key, expected in query.items():
        actual = document.get(key)
        if isinstance(expected, dict):
            if "$ne" in expected and actual == expected["$ne"]:
                return False
            if "$type" in expected:
                target = expected["$type"]
                if target == "string" and not isinstance(actual, str):
                    return False
        elif actual != expected:
            return False
    return True


class SQLiteCursor(list[dict[str, Any]]):
    def sort(self, key: str, direction: int) -> SQLiteCursor:
        return SQLiteCursor(sorted(self, key=lambda row: row.get(key), reverse=direction < 0))

    def limit(self, count: int) -> SQLiteCursor:
        return SQLiteCursor(self[:count])


class DeleteResult:
    def __init__(self, deleted_count: int) -> None:
        self.deleted_count = deleted_count


class SQLiteCollection:
    def __init__(self, database: SQLiteDatabase, name: str, key: str) -> None:
        self.database = database
        self.name = name
        self.key = key
        self.table = f'"{name}"'
        with database.lock:
            database.connection.execute(
                f"CREATE TABLE IF NOT EXISTS {self.table} "
                f'("{key}" TEXT PRIMARY KEY, "document" TEXT NOT NULL)'
            )
            database.connection.commit()

    def create_index(self, key: str, unique: bool = True, name: str | None = None) -> str:
        if key != self.key or not unique:
            raise ValueError(f"Unsupported index definition for {self.name}.{key}")
        return name or f"unique_{key}"

    def insert_one(self, document: dict[str, Any]) -> None:
        payload = json.dumps(document, default=_json_default, separators=(",", ":"))
        with self.database.lock:
            try:
                self.database.connection.execute(
                    f"INSERT INTO {self.table} (\"{self.key}\", \"document\") VALUES (?, ?)",
                    (document[self.key], payload),
                )
                self.database.connection.commit()
            except sqlite3.Error:
                self.database.connection.rollback()
                raise

    def replace_one(
        self,
        query: dict[str, Any],
        document: dict[str, Any],
        upsert: bool = False,
    ) -> None:
        with self.database.lock:
            current = self._find_raw(query)
            if current is None:
                if upsert:
                    self._insert_locked(document)
                return
            key_value = current[self.key]
            payload = json.dumps(document, default=_json_default, separators=(",", ":"))
            try:
                self.database.connection.execute(
                    f"UPDATE {self.table} SET \"{self.key}\" = ?, \"document\" = ? "
                    f"WHERE \"{self.key}\" = ?",
                    (document[self.key], payload, key_value),
                )
                self.database.connection.commit()
            except sqlite3.Error:
                self.database.connection.rollback()
                raise

    def find_one(
        self,
        query: dict[str, Any],
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        with self.database.lock:
            document = self._find_raw(query)
            return _project(document, projection) if document is not None else None

    def find(
        self,
        query: dict[str, Any] | None = None,
        projection: dict[str, int] | None = None,
    ) -> SQLiteCursor:
        query = query or {}
        with self.database.lock:
            documents = self.database.connection.execute(
                f"SELECT \"document\" FROM {self.table}"
            ).fetchall()
            return SQLiteCursor(
                _project(document, projection)
                for (payload,) in documents
                if _matches(document := json.loads(payload), query)
            )

    def find_one_and_update(
        self,
        query: dict[str, Any],
        update: dict[str, dict[str, Any]],
        **_: Any,
    ) -> dict[str, Any] | None:
        with self.database.lock:
            document = self._find_raw(query)
            if document is None:
                return None
            document.update(update.get("$set", {}))
            for key, value in update.get("$push", {}).items():
                document.setdefault(key, []).append(value)
            payload = json.dumps(document, default=_json_default, separators=(",", ":"))
            try:
                self.database.connection.execute(
                    f"UPDATE {self.table} SET \"document\" = ? WHERE \"{self.key}\" = ?",
                    (payload, document[self.key]),
                )
                self.database.connection.commit()
            except sqlite3.Error:
                self.database.connection.rollback()
                raise
            return dict(document)

    def delete_one(self, query: dict[str, Any]) -> DeleteResult:
        with self.database.lock:
            document = self._find_raw(query)
            if document is None:
                return DeleteResult(0)
            cursor = self.database.connection.execute(
                f"DELETE FROM {self.table} WHERE \"{self.key}\" = ?",
                (document[self.key],),
            )
            self.database.connection.commit()
            return DeleteResult(cursor.rowcount)

    def count_documents(self, query: dict[str, Any]) -> int:
        return sum(1 for _ in self.find(query))

    def _find_raw(self, query: dict[str, Any]) -> dict[str, Any] | None:
        rows = self.database.connection.execute(
            f"SELECT \"document\" FROM {self.table}"
        ).fetchall()
        for (payload,) in rows:
            document = json.loads(payload)
            if _matches(document, query):
                return document
        return None

    def _insert_locked(self, document: dict[str, Any]) -> None:
        payload = json.dumps(document, default=_json_default, separators=(",", ":"))
        self.database.connection.execute(
            f"INSERT INTO {self.table} (\"{self.key}\", \"document\") VALUES (?, ?)",
            (document[self.key], payload),
        )


class SQLiteDatabase:
    def __init__(self, path: str, collection_keys: dict[str, str]) -> None:
        self.lock = RLock()
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA busy_timeout=5000")
        self.collections = {
            name: SQLiteCollection(self, name, key)
            for name, key in collection_keys.items()
        }

    def __getitem__(self, name: str) -> SQLiteCollection:
        return self.collections[name]

    def close(self) -> None:
        with self.lock:
            self.connection.close()

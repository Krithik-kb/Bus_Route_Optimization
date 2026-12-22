import sqlite3
from typing import Any

from app.database.sqlite_store import SQLiteCollection
from app.services.errors import RecordConflict


def create_record(collection: SQLiteCollection, key: str, document: dict[str, Any]) -> dict[str, Any]:
    try:
        collection.insert_one(document)
    except sqlite3.IntegrityError as exc:
        raise RecordConflict(f"A record with this {key} already exists.") from exc
    return document


def list_records(collection: SQLiteCollection, key: str) -> list[dict[str, Any]]:
    return [
        {field: value for field, value in document.items() if field != "_id"}
        for document in collection.find({}, {"_id": 0}).sort(key, 1)
    ]


def update_record(
    collection: SQLiteCollection,
    key: str,
    record_id: str,
    changes: dict[str, Any],
) -> dict[str, Any] | None:
    try:
        return collection.find_one_and_update(
            {key: record_id},
            {"$set": changes},
            projection={"_id": 0},
        )
    except sqlite3.IntegrityError as exc:
        raise RecordConflict(f"A record with this {key} already exists.") from exc


def delete_record(collection: SQLiteCollection, key: str, record_id: str) -> bool:
    return collection.delete_one({key: record_id}).deleted_count == 1

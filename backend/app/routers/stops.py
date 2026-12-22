from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import ValidationError

from app.database.connection import Database, get_database
from app.schemas.stops import StopCreate, StopUpdate
from app.services.errors import RecordConflict
from app.services.repository import create_record, delete_record, list_records, update_record

router = APIRouter(prefix="/stops", tags=["stops"])


def require_bus_if_assigned(database: Database, bus_id: str | None) -> None:
    if bus_id is not None and database["buses"].find_one({"bus_id": bus_id}, {"_id": 1}) is None:
        raise HTTPException(status_code=422, detail="assigned_bus_id does not reference an existing bus.")


@router.post("", response_model=StopCreate, status_code=status.HTTP_201_CREATED)
def create_stop(stop: StopCreate, database: Database = Depends(get_database)) -> StopCreate:
    require_bus_if_assigned(database, stop.assigned_bus_id)
    record = create_record(database["stops"], "stop_id", stop.model_dump())
    return StopCreate.model_validate(record)


@router.get("", response_model=list[StopCreate])
def get_stops(database: Database = Depends(get_database)) -> list[StopCreate]:
    return [StopCreate.model_validate(item) for item in list_records(database["stops"], "stop_id")]


@router.put("/{stop_id}", response_model=StopCreate)
def update_stop(
    stop_id: str,
    stop: StopUpdate,
    database: Database = Depends(get_database),
) -> StopCreate:
    current = database["stops"].find_one({"stop_id": stop_id}, {"_id": 0})
    if current is None:
        raise HTTPException(status_code=404, detail="Pickup stop not found.")

    changes = stop.model_dump(exclude_unset=True)
    merged = {**current, **changes}
    try:
        validated = StopCreate.model_validate(merged)
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.errors()) from exc

    require_bus_if_assigned(database, validated.assigned_bus_id)
    updated = update_record(
        database["stops"],
        "stop_id",
        stop_id,
        validated.model_dump(exclude={"stop_id"}),
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Pickup stop not found.")
    return StopCreate.model_validate(updated)


@router.delete("/{stop_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_stop(stop_id: str, database: Database = Depends(get_database)) -> Response:
    if database["students"].find_one({"pickup_stop_id": stop_id}, {"_id": 1}):
        raise RecordConflict("Pickup stop is referenced by one or more students.")
    if not delete_record(database["stops"], "stop_id", stop_id):
        raise HTTPException(status_code=404, detail="Pickup stop not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

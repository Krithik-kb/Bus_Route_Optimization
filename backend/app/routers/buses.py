from fastapi import APIRouter, Depends, HTTPException, Response, status
from app.database.connection import Database, get_database
from app.schemas.buses import BusCreate, BusUpdate
from app.services.errors import RecordConflict
from app.services.repository import create_record, delete_record, list_records, update_record

router = APIRouter(prefix="/buses", tags=["buses"])


@router.post("", response_model=BusCreate, status_code=status.HTTP_201_CREATED)
def create_bus(bus: BusCreate, database: Database = Depends(get_database)) -> BusCreate:
    record = create_record(database["buses"], "bus_id", bus.model_dump())
    return BusCreate.model_validate(record)


@router.get("", response_model=list[BusCreate])
def get_buses(database: Database = Depends(get_database)) -> list[BusCreate]:
    return [BusCreate.model_validate(item) for item in list_records(database["buses"], "bus_id")]


@router.put("/{bus_id}", response_model=BusCreate)
def update_bus(
    bus_id: str,
    bus: BusUpdate,
    database: Database = Depends(get_database),
) -> BusCreate:
    updated = update_record(
        database["buses"],
        "bus_id",
        bus_id,
        bus.model_dump(exclude_unset=True),
    )
    if updated is None:
        raise HTTPException(status_code=404, detail="Bus not found.")
    return BusCreate.model_validate(updated)


@router.delete("/{bus_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_bus(bus_id: str, database: Database = Depends(get_database)) -> Response:
    if database["stops"].find_one({"assigned_bus_id": bus_id}, {"_id": 1}):
        raise RecordConflict("Bus is referenced by an assigned pickup stop.")
    if not delete_record(database["buses"], "bus_id", bus_id):
        raise HTTPException(status_code=404, detail="Bus not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

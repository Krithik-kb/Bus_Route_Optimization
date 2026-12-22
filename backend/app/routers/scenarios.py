from fastapi import APIRouter, Depends

from app.database.connection import Database, get_database
from app.schemas.route_planning import SeedScenarioRequest, SeedScenarioResponse
from app.services.scenarios import build_seed_records

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.post("/seed", response_model=SeedScenarioResponse)
def seed_scenario(
    request: SeedScenarioRequest,
    database: Database = Depends(get_database),
) -> SeedScenarioResponse:
    buses, stops, students, school = build_seed_records(request)
    for collection_name, records, key in (
        ("buses", buses, "bus_id"),
        ("stops", stops, "stop_id"),
        ("students", students, "student_id"),
    ):
        collection = database[collection_name]
        for record in records:
            collection.replace_one({key: record[key]}, record, upsert=True)
    database["schools"].replace_one(
        {"school_id": school["school_id"]},
        school,
        upsert=True,
    )
    return SeedScenarioResponse(
        seed=request.seed,
        scenario=request.scenario,
        buses_seeded=len(buses),
        students_seeded=len(students),
        stops_seeded=len(stops),
        bus_capacities=[bus["capacity"] for bus in buses],
    )

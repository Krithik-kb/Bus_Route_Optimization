from typing import Any

from app.database.connection import Database
from app.schemas.route_planning import DepotInput
from app.services.repository import list_records
from app.services.route_engine import PlanningInputError, prepare_planning_data


def load_planning_inputs(
    database: Database,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, int],
    str,
    DepotInput,
]:
    school = database["schools"].find_one({"school_id": "primary"}, {"_id": 0})
    if school is None:
        raise PlanningInputError("Configure the school/depot or seed the simulated scenario first.")
    depot = DepotInput(
        name=school["name"],
        latitude=school["latitude"],
        longitude=school["longitude"],
    )
    buses, stops, demand, fingerprint = prepare_planning_data(
        list_records(database["buses"], "bus_id"),
        list_records(database["stops"], "stop_id"),
        list_records(database["students"], "student_id"),
        depot,
    )
    return buses, stops, demand, fingerprint, depot

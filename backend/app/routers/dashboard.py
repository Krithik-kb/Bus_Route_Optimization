from fastapi import APIRouter, Depends

from app.database.connection import Database, get_database
from app.schemas.dashboard import DashboardStats
from app.services.planning_inputs import load_planning_inputs
from app.services.route_engine import PlanningInputError

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(database: Database = Depends(get_database)) -> DashboardStats:
    stops = database["stops"]
    total_pickup_stops = stops.count_documents({})
    latest_plans = list(
        database["routes"]
        .find({}, {"_id": 0})
        .sort("created_at", -1)
        .limit(1)
    )
    latest_plan = latest_plans[0] if latest_plans else None
    try:
        current_fingerprint = load_planning_inputs(database)[3]
    except PlanningInputError:
        current_fingerprint = None
    if latest_plan and latest_plan["input_fingerprint"] != current_fingerprint:
        latest_plan = None
    assigned_stops = (
        sum(len(route["stops"]) for route in latest_plan["bus_routes"])
        if latest_plan
        else 0
    )
    unassigned_stops = (
        len(latest_plan["unassigned_stops"])
        if latest_plan
        else total_pickup_stops
    )
    return DashboardStats(
        total_available_buses=database["buses"].count_documents({}),
        total_students=database["students"].count_documents({}),
        total_pickup_stops=total_pickup_stops,
        total_estimated_distance_km=(
            latest_plan["total_estimated_distance_km"] if latest_plan else None
        ),
        assigned_stops=assigned_stops,
        unassigned_stops=unassigned_stops,
    )

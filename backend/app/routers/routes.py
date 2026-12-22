import csv
from datetime import datetime, timezone
from io import StringIO
from typing import Any, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import JSONResponse

from app.database.connection import Database, get_database
from app.schemas.route_planning import (
    CoordinatorApproval,
    DepotInput,
    RouteComparison,
    RoutePlan,
)
from app.services.planning_inputs import load_planning_inputs
from app.services.route_engine import (
    PlanningInputError,
    RouteSolverError,
    RouteValidationError,
    generate_route_plan,
)

router = APIRouter(prefix="/routes", tags=["routes"])


def _planning_inputs(
    database: Database,
) -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    dict[str, int],
    str,
    DepotInput,
]:
    try:
        return load_planning_inputs(database)
    except PlanningInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def _current_fingerprint(database: Database) -> str | None:
    try:
        return load_planning_inputs(database)[3]
    except PlanningInputError:
        return None


def _latest_document(database: Database, plan_type: str) -> dict[str, Any] | None:
    documents = list(
        database["routes"]
        .find(
            {"plan_type": plan_type},
            {"_id": 0, "input_snapshot": 0},
        )
        .sort("created_at", -1)
        .limit(1)
    )
    return documents[0] if documents else None


def _get_plan(database: Database, route_id: str) -> RoutePlan:
    document = database["routes"].find_one(
        {"route_id": route_id},
        {"_id": 0, "input_snapshot": 0},
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Route plan not found.")
    document["inputs_current"] = document["input_fingerprint"] == _current_fingerprint(database)
    return RoutePlan.model_validate(document)


def _persist_plan(database: Database, plan: RoutePlan) -> RoutePlan:
    database["routes"].insert_one(plan.model_dump(mode="python"))
    return plan


def _route_generation_error(exc: RuntimeError) -> HTTPException:
    if isinstance(exc, RouteValidationError):
        return HTTPException(status_code=500, detail=str(exc))
    return HTTPException(status_code=503, detail=str(exc))


@router.post("/baseline", response_model=RoutePlan, status_code=status.HTTP_201_CREATED)
def generate_baseline(database: Database = Depends(get_database)) -> RoutePlan:
    buses, stops, demand, fingerprint, depot = _planning_inputs(database)
    try:
        plan = generate_route_plan(
            plan_type="baseline",
            buses=buses,
            stops=stops,
            stop_demand=demand,
            depot=depot,
            input_fingerprint=fingerprint,
            route_id=uuid4().hex,
            created_at=datetime.now(timezone.utc),
        )
    except (PlanningInputError, RouteSolverError, RouteValidationError) as exc:
        if not isinstance(exc, PlanningInputError):
            raise _route_generation_error(exc) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _persist_plan(database, plan)


@router.post("/optimise", response_model=RoutePlan, status_code=status.HTTP_201_CREATED)
def optimise_routes(database: Database = Depends(get_database)) -> RoutePlan:
    buses, stops, demand, fingerprint, depot = _planning_inputs(database)
    baseline_document = _latest_document(database, "baseline")
    if baseline_document is None:
        raise HTTPException(status_code=409, detail="Generate a baseline route before optimisation.")
    if baseline_document["input_fingerprint"] != fingerprint:
        raise HTTPException(
            status_code=409,
            detail="Planning inputs changed after the baseline. Generate a new baseline first.",
        )
    try:
        plan = generate_route_plan(
            plan_type="optimised",
            buses=buses,
            stops=stops,
            stop_demand=demand,
            depot=depot,
            input_fingerprint=fingerprint,
            route_id=uuid4().hex,
            created_at=datetime.now(timezone.utc),
            baseline_route_id=baseline_document["route_id"],
        )
    except (PlanningInputError, RouteSolverError, RouteValidationError) as exc:
        if not isinstance(exc, PlanningInputError):
            raise _route_generation_error(exc) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _persist_plan(database, plan)


@router.get("/compare", response_model=RouteComparison)
def compare_routes(database: Database = Depends(get_database)) -> RouteComparison:
    latest_baseline = _latest_document(database, "baseline")
    optimised_document = _latest_document(database, "optimised")
    if latest_baseline is None and optimised_document is not None:
        baseline_document = database["routes"].find_one(
            {"route_id": optimised_document.get("baseline_route_id")},
            {"_id": 0, "input_snapshot": 0},
        )
    elif (
        latest_baseline is not None
        and optimised_document is not None
        and latest_baseline["input_fingerprint"] == optimised_document["input_fingerprint"]
    ):
        baseline_document = latest_baseline
    else:
        baseline_document = latest_baseline
        optimised_document = None

    fingerprint = _current_fingerprint(database)
    if baseline_document is not None:
        baseline_document["inputs_current"] = baseline_document["input_fingerprint"] == fingerprint
    if optimised_document is not None:
        optimised_document["inputs_current"] = optimised_document["input_fingerprint"] == fingerprint
    baseline = RoutePlan.model_validate(baseline_document) if baseline_document else None
    optimised = (
        RoutePlan.model_validate(optimised_document) if optimised_document else None
    )
    if baseline is None or optimised is None:
        return RouteComparison(
            baseline=baseline,
            optimised=optimised,
            estimated_distance_reduction_km=None,
            estimated_distance_reduction_percent=None,
        )
    if baseline.input_fingerprint != optimised.input_fingerprint:
        raise HTTPException(status_code=409, detail="Route plans use different planning inputs.")

    reduction = (
        baseline.total_estimated_distance_km
        - optimised.total_estimated_distance_km
    )
    percent = (
        100 * reduction / baseline.total_estimated_distance_km
        if baseline.total_estimated_distance_km
        else None
    )
    return RouteComparison(
        baseline=baseline,
        optimised=optimised,
        estimated_distance_reduction_km=reduction,
        estimated_distance_reduction_percent=percent,
    )


@router.get("", response_model=list[RoutePlan])
@router.get("/history", response_model=list[RoutePlan])
def route_history(database: Database = Depends(get_database)) -> list[RoutePlan]:
    documents = list(
        database["routes"]
        .find({}, {"_id": 0, "input_snapshot": 0})
        .sort("created_at", -1)
        .limit(100)
    )
    fingerprint = _current_fingerprint(database)
    for document in documents:
        document["inputs_current"] = document["input_fingerprint"] == fingerprint
    return [RoutePlan.model_validate(document) for document in documents]


@router.post("/{route_id}/approve", response_model=RoutePlan)
def approve_route(
    route_id: str,
    approval: CoordinatorApproval,
    database: Database = Depends(get_database),
) -> RoutePlan:
    current = database["routes"].find_one(
        {"route_id": route_id},
        {"_id": 0, "input_snapshot": 0},
    )
    if current is None:
        raise HTTPException(status_code=404, detail="Route plan not found.")
    if current["plan_type"] != "optimised":
        raise HTTPException(status_code=409, detail="Only optimised route plans can be approved.")
    if current["plan_status"] != "feasible" or current["unassigned_stops"]:
        raise HTTPException(
            status_code=409,
            detail="An infeasible plan with unassigned stops cannot be approved.",
        )
    if current["input_fingerprint"] != _current_fingerprint(database):
        raise HTTPException(
            status_code=409,
            detail="Planning inputs changed after this version was generated; create a current plan first.",
        )
    if current.get("approved"):
        raise HTTPException(status_code=409, detail="This route plan is already approved.")

    approved_at = datetime.now(timezone.utc)
    updated = database["routes"].find_one_and_update(
        {"route_id": route_id, "approved": {"$ne": True}},
        {
            "$set": {
                "approved": True,
                "approved_by": approval.coordinator_name,
                "approved_at": approved_at,
            },
            "$push": {
                "approval_history": {
                    "coordinator_name": approval.coordinator_name,
                    "approved_at": approved_at,
                }
            },
        },
        projection={"_id": 0, "input_snapshot": 0},
    )
    if updated is None:
        raise HTTPException(status_code=409, detail="This route plan is already approved.")
    updated["inputs_current"] = True
    return RoutePlan.model_validate(updated)


@router.get("/{route_id}/export")
def export_route(
    route_id: str,
    format: Literal["json", "csv"] = "json",
    database: Database = Depends(get_database),
) -> Response:
    plan = _get_plan(database, route_id)
    if format == "json":
        return JSONResponse(
            content=plan.model_dump(mode="json"),
            headers={"Content-Disposition": f'attachment; filename="route-{route_id}.json"'},
        )

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "plan_type", "plan_status", "distance_method", "inputs_current",
            "estimated_distance_km", "bus_id",
            "capacity", "assigned_students", "remaining_seats", "sequence",
            "stop_id", "stop_name", "stop_student_count", "assignment_status",
            "unassigned_reason",
        ]
    )
    for route in plan.bus_routes:
        if not route.stops:
            writer.writerow(
                [
                    plan.plan_type, plan.plan_status, plan.distance_method,
                    plan.inputs_current, route.distance_km, route.bus_id,
                    route.capacity, route.assigned_students, route.remaining_seats,
                    "", "", "", "", "assigned", "",
                ]
            )
        for stop in route.stops:
            writer.writerow(
                [
                    plan.plan_type, plan.plan_status, plan.distance_method,
                    plan.inputs_current, route.distance_km, route.bus_id,
                    route.capacity, route.assigned_students, route.remaining_seats,
                    stop.sequence, stop.stop_id, stop.name, stop.student_count,
                    "assigned", "",
                ]
            )
    for stop in plan.unassigned_stops:
        writer.writerow(
            [
                plan.plan_type, plan.plan_status, plan.distance_method,
                plan.inputs_current, plan.total_estimated_distance_km,
                "", "", "", "", "", stop.stop_id, stop.name, stop.student_count,
                "unassigned", stop.reason,
            ]
        )
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="route-{route_id}.csv"'},
    )


@router.get("/{route_id}", response_model=RoutePlan)
def get_route(route_id: str, database: Database = Depends(get_database)) -> RoutePlan:
    return _get_plan(database, route_id)

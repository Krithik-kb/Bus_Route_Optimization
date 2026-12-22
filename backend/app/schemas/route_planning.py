from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import RecordId, RecordSchema
from app.validators.geo import Latitude, Longitude


class DepotInput(RecordSchema):
    name: str = Field(min_length=1, max_length=160)
    latitude: Latitude
    longitude: Longitude


class SchoolDepot(DepotInput):
    school_id: Literal["primary"] = "primary"
    simulated: bool = False


class SeedScenarioRequest(RecordSchema):
    seed: int = Field(default=9, ge=0, le=2**32 - 1)
    scenario: Literal["standard", "capacity_shortage"] = "standard"
    depot: DepotInput = Field(
        default_factory=lambda: DepotInput(
            name="Simulated School Depot",
            latitude=40.7128,
            longitude=-74.006,
        )
    )


class SeedScenarioResponse(RecordSchema):
    seed: int
    scenario: str
    simulated: Literal[True] = True
    buses_seeded: int
    students_seeded: int
    stops_seeded: int
    bus_capacities: list[int]


class Coordinate(RecordSchema):
    latitude: Latitude
    longitude: Longitude


class StopVisit(Coordinate):
    stop_id: RecordId
    name: str
    sequence: int = Field(ge=1)
    student_count: int = Field(ge=0)


class BusRoute(RecordSchema):
    bus_id: RecordId
    capacity: int = Field(gt=0)
    assigned_students: int = Field(ge=0)
    remaining_seats: int = Field(ge=0)
    capacity_utilisation_percent: float = Field(ge=0, le=100)
    distance_km: float = Field(ge=0)
    stops: list[StopVisit]
    path: list[Coordinate]


class UnassignedStop(RecordSchema):
    stop_id: RecordId
    name: str
    student_count: int = Field(ge=0)
    reason: str


class RouteValidation(RecordSchema):
    valid: bool
    violations: list[str]


class ApprovalRecord(RecordSchema):
    coordinator_name: str
    approved_at: datetime


class RoutePlan(RecordSchema):
    route_id: RecordId
    plan_type: Literal["baseline", "optimised"]
    baseline_route_id: RecordId | None = None
    inputs_current: bool = True
    plan_status: Literal["feasible", "infeasible"]
    solver_status: str
    created_at: datetime
    input_fingerprint: str
    distance_method: Literal["Haversine straight-line estimate"]
    total_estimated_distance_km: float = Field(ge=0)
    bus_routes: list[BusRoute]
    unassigned_stops: list[UnassignedStop]
    validation: RouteValidation
    approved: bool = False
    approved_by: str | None = None
    approved_at: datetime | None = None
    approval_history: list[ApprovalRecord] = Field(default_factory=list)


class RouteComparison(RecordSchema):
    baseline: RoutePlan | None
    optimised: RoutePlan | None
    estimated_distance_reduction_km: float | None
    estimated_distance_reduction_percent: float | None


class CoordinatorApproval(RecordSchema):
    coordinator_name: str = Field(min_length=1, max_length=120)


class CSVRowError(RecordSchema):
    row: int = Field(ge=2)
    student_id: str | None = None
    message: str


class CSVImportResult(RecordSchema):
    total_rows: int = Field(ge=0)
    inserted_rows: int = Field(ge=0)
    rejected_rows: int = Field(ge=0)
    errors: list[CSVRowError]

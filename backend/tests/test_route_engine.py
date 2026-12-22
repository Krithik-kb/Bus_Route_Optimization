from datetime import datetime, timezone

from app.schemas.route_planning import DepotInput, SeedScenarioRequest
from app.services.distance import haversine_distance_matrix
from app.services.route_engine import generate_route_plan, prepare_planning_data
from app.services.scenarios import build_seed_records


def _scenario(scenario: str = "standard"):
    request = SeedScenarioRequest(seed=42, scenario=scenario)
    buses, stops, students, _ = build_seed_records(request)
    depot = request.depot
    ordered_buses, ordered_stops, demand, fingerprint = prepare_planning_data(
        buses,
        stops,
        students,
        depot,
    )
    return ordered_buses, ordered_stops, demand, fingerprint, depot


def _plan(plan_type: str, scenario: str = "standard"):
    buses, stops, demand, fingerprint, depot = _scenario(scenario)
    return generate_route_plan(
        plan_type=plan_type,
        buses=buses,
        stops=stops,
        stop_demand=demand,
        depot=DepotInput.model_validate(depot.model_dump()),
        input_fingerprint=fingerprint,
        route_id=f"TEST-{plan_type.upper()}",
        created_at=datetime.now(timezone.utc),
    )


def test_seeded_scenario_is_reproducible_with_five_buses_and_150_students() -> None:
    request = SeedScenarioRequest(seed=42)
    first = build_seed_records(request)
    second = build_seed_records(request)

    assert first == second
    buses, stops, students, _ = first
    assert len(buses) == 5
    assert len(students) == 150
    assert len(stops) == 15


def test_haversine_matrix_is_symmetric_and_uses_straight_line_distance() -> None:
    matrix = haversine_distance_matrix(
        [
            DepotInput(name="A", latitude=0, longitude=0),
            DepotInput(name="B", latitude=1, longitude=0),
        ]
    )

    assert matrix[0, 0] == 0
    assert matrix[0, 1] == matrix[1, 0]
    assert 111 < matrix[0, 1] < 112


def test_baseline_and_cvrp_cover_all_stops_without_capacity_violations() -> None:
    for plan_type in ("baseline", "optimised"):
        plan = _plan(plan_type)

        assert plan.plan_status == "feasible"
        assert plan.validation.valid
        assert plan.unassigned_stops == []
        assert sum(len(route.stops) for route in plan.bus_routes) == 15
        assert all(route.assigned_students <= route.capacity for route in plan.bus_routes)
        assert plan.total_estimated_distance_km > 0


def test_capacity_shortage_lists_every_unassigned_stop_with_a_reason() -> None:
    plan = _plan("optimised", "capacity_shortage")

    assert plan.plan_status == "infeasible"
    assert len(plan.unassigned_stops) == 5
    assert all(stop.reason for stop in plan.unassigned_stops)
    assert plan.validation.valid
    assert sum(len(route.stops) for route in plan.bus_routes) + len(plan.unassigned_stops) == 15

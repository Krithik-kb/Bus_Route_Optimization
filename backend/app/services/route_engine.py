from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from typing import Any, Literal

import numpy as np
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from app.schemas.route_planning import (
    BusRoute,
    Coordinate,
    DepotInput,
    RoutePlan,
    RouteValidation,
    StopVisit,
    UnassignedStop,
)
from app.services.distance import haversine_distance_matrix
from app.services.route_validation import validate_route_coverage_and_capacity

UNASSIGNED_PENALTY_METERS = 10**12


class PlanningInputError(ValueError):
    """Raised when saved records cannot form valid route-planning inputs."""


class RouteSolverError(RuntimeError):
    """Raised when the OR-Tools solver cannot return a route solution."""


class RouteValidationError(RuntimeError):
    """Raised when an independently checked route violates planning invariants."""


def prepare_planning_data(
    buses: list[dict[str, Any]],
    stops: list[dict[str, Any]],
    students: list[dict[str, Any]],
    depot: DepotInput,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, int], str]:
    if not buses:
        raise PlanningInputError("Add at least one bus before generating routes.")
    if not stops:
        raise PlanningInputError("Add at least one pickup stop before generating routes.")

    stop_ids = {stop["stop_id"] for stop in stops}
    demand = Counter(student["pickup_stop_id"] for student in students)
    missing_references = sorted(set(demand) - stop_ids)
    if missing_references:
        raise PlanningInputError(
            f"Students reference missing pickup stops: {', '.join(missing_references)}."
        )

    ordered_buses = sorted(buses, key=lambda bus: bus["bus_id"])
    ordered_stops = sorted(stops, key=lambda stop: stop["stop_id"])
    stop_demand = {stop["stop_id"]: demand[stop["stop_id"]] for stop in ordered_stops}
    fingerprint_data = {
        "buses": ordered_buses,
        "stops": ordered_stops,
        "demand": stop_demand,
        "depot": depot.model_dump(),
    }
    fingerprint = sha256(
        json.dumps(fingerprint_data, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return ordered_buses, ordered_stops, stop_demand, fingerprint


def generate_route_plan(
    *,
    plan_type: Literal["baseline", "optimised"],
    buses: list[dict[str, Any]],
    stops: list[dict[str, Any]],
    stop_demand: dict[str, int],
    depot: DepotInput,
    input_fingerprint: str,
    route_id: str,
    created_at: datetime,
    baseline_route_id: str | None = None,
) -> RoutePlan:
    ordered_buses = sorted(buses, key=lambda bus: bus["bus_id"])
    ordered_stops = sorted(stops, key=lambda stop: stop["stop_id"])
    bus_capacities = {bus["bus_id"]: bus["capacity"] for bus in ordered_buses}
    points = [
        Coordinate(latitude=depot.latitude, longitude=depot.longitude),
        *[
            Coordinate(latitude=stop["latitude"], longitude=stop["longitude"])
            for stop in ordered_stops
        ],
    ]
    distances = haversine_distance_matrix(points)
    demands = [stop_demand[stop["stop_id"]] for stop in ordered_stops]

    if not ordered_buses:
        routes: list[BusRoute] = []
        unassigned = [
            _unassigned(stop, stop_demand, "No available buses.")
            for stop in ordered_stops
        ]
        solver_status = "infeasible_no_buses"
    elif plan_type == "baseline":
        routes, unassigned = _generate_nearest_neighbour(
            ordered_buses, ordered_stops, stop_demand, distances, depot
        )
        solver_status = "nearest_neighbour"
    else:
        routes, unassigned, solver_status = _generate_cvrp(
            ordered_buses, ordered_stops, stop_demand, distances, depot
        )

    violations = validate_route_coverage_and_capacity(
        {stop["stop_id"] for stop in ordered_stops},
        bus_capacities,
        routes,
        unassigned,
    )
    if violations:
        raise RouteValidationError("Independent route validation failed: " + " ".join(violations))

    total_distance = sum(route.distance_km for route in routes)
    return RoutePlan(
        route_id=route_id,
        plan_type=plan_type,
        baseline_route_id=baseline_route_id,
        plan_status="infeasible" if unassigned else "feasible",
        solver_status=solver_status,
        created_at=created_at,
        input_fingerprint=input_fingerprint,
        distance_method="Haversine straight-line estimate",
        total_estimated_distance_km=total_distance,
        bus_routes=routes,
        unassigned_stops=unassigned,
        validation=RouteValidation(valid=True, violations=[]),
    )


def _generate_nearest_neighbour(
    buses: list[dict[str, Any]],
    stops: list[dict[str, Any]],
    demand: dict[str, int],
    distances: np.ndarray,
    depot: DepotInput,
) -> tuple[list[BusRoute], list[UnassignedStop]]:
    available = {stop["stop_id"] for stop in stops}
    routes: list[BusRoute] = []

    for bus in buses:
        remaining = bus["capacity"]
        current_node = 0
        selected: list[dict[str, Any]] = []

        while True:
            candidates = [
                stop for stop in stops
                if stop["stop_id"] in available
                and demand[stop["stop_id"]] <= remaining
            ]
            if not candidates:
                break
            next_stop = min(
                candidates,
                key=lambda stop: (
                    distances[current_node, _stop_node(stop, stops)],
                    stop["stop_id"],
                ),
            )
            available.remove(next_stop["stop_id"])
            selected.append(next_stop)
            remaining -= demand[next_stop["stop_id"]]
            current_node = _stop_node(next_stop, stops)

        routes.append(
            _build_bus_route(
                bus,
                selected,
                demand,
                distances,
                depot,
                stops,
            )
        )

    unassigned = [
        _unassigned(stop, demand, _unassigned_reason(stop, demand, buses))
        for stop in stops if stop["stop_id"] in available
    ]
    return routes, unassigned


def _generate_cvrp(
    buses: list[dict[str, Any]],
    stops: list[dict[str, Any]],
    demand: dict[str, int],
    distances: np.ndarray,
    depot: DepotInput,
) -> tuple[list[BusRoute], list[UnassignedStop], str]:
    if not stops:
        return [
            _build_bus_route(bus, [], demand, distances, depot, stops)
            for bus in buses
        ], [], "no_stops"

    manager = pywrapcp.RoutingIndexManager(len(stops) + 1, len(buses), 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_callback(from_index: int, to_index: int) -> int:
        from_node = manager.IndexToNode(from_index)
        to_node = manager.IndexToNode(to_index)
        return int(round(float(distances[from_node, to_node]) * 1000))

    distance_callback_index = routing.RegisterTransitCallback(distance_callback)
    routing.SetArcCostEvaluatorOfAllVehicles(distance_callback_index)

    def demand_callback(from_index: int) -> int:
        node = manager.IndexToNode(from_index)
        return 0 if node == 0 else demand[stops[node - 1]["stop_id"]]

    demand_callback_index = routing.RegisterUnaryTransitCallback(demand_callback)
    routing.AddDimensionWithVehicleCapacity(
        demand_callback_index,
        0,
        [bus["capacity"] for bus in buses],
        True,
        "Capacity",
    )

    for node in range(1, len(stops) + 1):
        routing.AddDisjunction(
            [manager.NodeToIndex(node)],
            UNASSIGNED_PENALTY_METERS,
        )

    search_parameters = pywrapcp.DefaultRoutingSearchParameters()
    search_parameters.first_solution_strategy = (
        routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    )
    search_parameters.local_search_metaheuristic = (
        routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    search_parameters.time_limit.seconds = 5
    solution = routing.SolveWithParameters(search_parameters)
    if solution is None:
        raise RouteSolverError("The CVRP solver did not return a valid solution.")

    routes: list[BusRoute] = []
    for vehicle_index, bus in enumerate(buses):
        index = routing.Start(vehicle_index)
        ordered: list[dict[str, Any]] = []
        while not routing.IsEnd(index):
            node = manager.IndexToNode(index)
            if node != 0:
                ordered.append(stops[node - 1])
            index = solution.Value(routing.NextVar(index))
        routes.append(_build_bus_route(bus, ordered, demand, distances, depot, stops))

    unassigned = []
    for node, stop in enumerate(stops, start=1):
        index = manager.NodeToIndex(node)
        if solution.Value(routing.NextVar(index)) == index:
            unassigned.append(_unassigned(stop, demand, _unassigned_reason(stop, demand, buses)))

    return routes, unassigned, f"ortools_solution_found_{routing.status()}"


def _build_bus_route(
    bus: dict[str, Any],
    stops: list[dict[str, Any]],
    demand: dict[str, int],
    distances: np.ndarray,
    depot: DepotInput,
    all_stops: list[dict[str, Any]],
) -> BusRoute:
    ordered_stops = [
        StopVisit(
            stop_id=stop["stop_id"],
            name=stop["name"],
            latitude=stop["latitude"],
            longitude=stop["longitude"],
            sequence=sequence,
            student_count=demand[stop["stop_id"]],
        )
        for sequence, stop in enumerate(stops, start=1)
    ]
    node_indices = [0] + [_stop_node(stop, all_stops) for stop in stops]
    distance_km = sum(
        float(distances[from_node, to_node])
        for from_node, to_node in zip(node_indices, node_indices[1:])
    )
    if stops:
        distance_km += float(distances[node_indices[-1], 0])

    assigned_students = sum(stop.student_count for stop in ordered_stops)
    path = [Coordinate(latitude=depot.latitude, longitude=depot.longitude)]
    path.extend(
        Coordinate(latitude=stop.latitude, longitude=stop.longitude)
        for stop in ordered_stops
    )
    if ordered_stops:
        path.append(Coordinate(latitude=depot.latitude, longitude=depot.longitude))

    return BusRoute(
        bus_id=bus["bus_id"],
        capacity=bus["capacity"],
        assigned_students=assigned_students,
        remaining_seats=bus["capacity"] - assigned_students,
        capacity_utilisation_percent=round(100 * assigned_students / bus["capacity"], 2),
        distance_km=distance_km,
        stops=ordered_stops,
        path=path,
    )


def _stop_node(stop: dict[str, Any], ordered_stops: list[dict[str, Any]]) -> int:
    return ordered_stops.index(stop) + 1


def _unassigned(
    stop: dict[str, Any],
    demand: dict[str, int],
    reason: str,
) -> UnassignedStop:
    return UnassignedStop(
        stop_id=stop["stop_id"],
        name=stop["name"],
        student_count=demand[stop["stop_id"]],
        reason=reason,
    )


def _unassigned_reason(
    stop: dict[str, Any],
    demand: dict[str, int],
    buses: list[dict[str, Any]],
) -> str:
    if not buses:
        return "No available buses."
    if demand[stop["stop_id"]] > max(bus["capacity"] for bus in buses):
        return "Stop demand exceeds the seating capacity of every bus."
    return "Insufficient remaining fleet capacity for this stop."

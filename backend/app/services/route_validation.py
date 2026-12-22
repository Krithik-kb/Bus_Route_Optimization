from collections import Counter

from app.schemas.route_planning import BusRoute, UnassignedStop


def validate_route_coverage_and_capacity(
    expected_stop_ids: set[str],
    bus_capacities: dict[str, int],
    bus_routes: list[BusRoute],
    unassigned_stops: list[UnassignedStop],
) -> list[str]:
    violations: list[str] = []
    seen_stops: list[str] = []
    seen_buses: set[str] = set()

    for route in bus_routes:
        if route.bus_id in seen_buses:
            violations.append(f"Bus {route.bus_id} appears more than once.")
        seen_buses.add(route.bus_id)
        expected_capacity = bus_capacities.get(route.bus_id)
        if expected_capacity is None:
            violations.append(f"Route references unknown bus {route.bus_id}.")
        elif route.capacity != expected_capacity:
            violations.append(f"Capacity for bus {route.bus_id} does not match fleet data.")
        expected_students = sum(stop.student_count for stop in route.stops)
        if route.assigned_students != expected_students:
            violations.append(f"Assigned student count for bus {route.bus_id} is inconsistent.")
        if route.assigned_students > route.capacity:
            violations.append(f"Bus {route.bus_id} exceeds its seating capacity.")
        if route.remaining_seats != route.capacity - route.assigned_students:
            violations.append(f"Remaining seats for bus {route.bus_id} are inconsistent.")
        expected_utilisation = round(100 * route.assigned_students / route.capacity, 2)
        if route.capacity_utilisation_percent != expected_utilisation:
            violations.append(f"Capacity utilisation for bus {route.bus_id} is inconsistent.")
        seen_stops.extend(stop.stop_id for stop in route.stops)

    seen_stops.extend(stop.stop_id for stop in unassigned_stops)
    seen_set = set(seen_stops)
    duplicates = sorted(stop_id for stop_id, count in Counter(seen_stops).items() if count > 1)
    if duplicates:
        violations.append(f"Stops are assigned more than once: {', '.join(duplicates)}.")

    missing = sorted(expected_stop_ids - seen_set)
    if missing:
        violations.append(f"Stops are not assigned or listed as unassigned: {', '.join(missing)}.")

    unexpected = sorted(seen_set - expected_stop_ids)
    if unexpected:
        violations.append(f"Plan contains unknown stops: {', '.join(unexpected)}.")

    expected_buses = set(bus_capacities)
    missing_buses = sorted(expected_buses - seen_buses)
    if missing_buses:
        violations.append(f"Fleet buses are missing from the plan: {', '.join(missing_buses)}.")

    return violations

import random
from typing import Any

from app.schemas.route_planning import SeedScenarioRequest

STOP_COUNT = 15
STUDENTS_PER_STOP = 10
BUS_COUNT = 5


def build_seed_records(
    request: SeedScenarioRequest,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    generator = random.Random(request.seed)
    bus_capacity = 30 if request.scenario == "standard" else 20
    buses = [
        {"bus_id": f"SIM-BUS-{number:03d}", "capacity": bus_capacity}
        for number in range(1, BUS_COUNT + 1)
    ]

    stops: list[dict[str, Any]] = []
    for number in range(1, STOP_COUNT + 1):
        stops.append(
            {
                "stop_id": f"SIM-STOP-{number:03d}",
                "name": f"Simulated Pickup Stop {number:02d}",
                "latitude": request.depot.latitude + generator.uniform(-0.035, 0.035),
                "longitude": request.depot.longitude + generator.uniform(-0.045, 0.045),
                "assigned_bus_id": None,
            }
        )

    pickup_assignments = [
        stop["stop_id"]
        for stop in stops
        for _ in range(STUDENTS_PER_STOP)
    ]
    generator.shuffle(pickup_assignments)
    students = [
        {
            "student_id": f"SIM-STUDENT-{number:03d}",
            "name": f"Simulated Student {number:03d}",
            "pickup_stop_id": pickup_assignments[number - 1],
        }
        for number in range(1, STUDENTS_PER_STOP * STOP_COUNT + 1)
    ]
    school = {
        "school_id": "primary",
        "name": request.depot.name,
        "latitude": request.depot.latitude,
        "longitude": request.depot.longitude,
        "simulated": True,
    }
    return buses, stops, students, school

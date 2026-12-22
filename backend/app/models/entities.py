from typing import TypedDict


class BusDocument(TypedDict):
    bus_id: str
    capacity: int


class StudentDocument(TypedDict):
    student_id: str
    name: str
    pickup_stop_id: str


class StopDocument(TypedDict):
    stop_id: str
    name: str
    latitude: float
    longitude: float
    assigned_bus_id: str | None


COLLECTION_KEYS = {
    "buses": "bus_id",
    "students": "student_id",
    "stops": "stop_id",
    "routes": "route_id",
    "schools": "school_id",
}

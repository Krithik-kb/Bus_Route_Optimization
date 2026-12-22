from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_available_buses: int
    total_students: int
    total_pickup_stops: int
    total_estimated_distance_km: float | None
    assigned_stops: int
    unassigned_stops: int

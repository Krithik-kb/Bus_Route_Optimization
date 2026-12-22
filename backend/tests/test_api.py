import asyncio
from collections.abc import Iterator
from typing import Any

from httpx import ASGITransport, AsyncClient, Response
import pytest

from app.database.connection import get_database
from app.database.sqlite_store import SQLiteDatabase
from app.main import app
from app.models.entities import COLLECTION_KEYS


class ApiClient:
    async def _request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
        files: dict[str, tuple[str, bytes, str]] | None = None,
    ) -> Response:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, json=json, files=files)

    def get(self, path: str) -> Response:
        return asyncio.run(self._request("GET", path))

    def post(self, path: str, json: dict[str, Any]) -> Response:
        return asyncio.run(self._request("POST", path, json))

    def put(self, path: str, json: dict[str, Any]) -> Response:
        return asyncio.run(self._request("PUT", path, json))

    def delete(self, path: str) -> Response:
        return asyncio.run(self._request("DELETE", path))

    def upload(self, path: str, filename: str, content: bytes) -> Response:
        return asyncio.run(
            self._request(
                "POST",
                path,
                files={"file": (filename, content, "text/csv")},
            )
        )


@pytest.fixture
def client(tmp_path) -> Iterator[ApiClient]:
    database = SQLiteDatabase(str(tmp_path / "api-tests.db"), COLLECTION_KEYS)
    app.dependency_overrides[get_database] = lambda: database
    try:
        yield ApiClient()
    finally:
        app.dependency_overrides.clear()
        database.close()


def test_health_endpoint_does_not_require_database() -> None:
    response = ApiClient().get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "routewise-api"}


def test_swagger_documentation_is_enabled() -> None:
    client = ApiClient()
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200


def test_bus_capacity_must_be_positive(client: ApiClient) -> None:
    response = client.post("/buses", json={"bus_id": "BUS-01", "capacity": 0})
    assert response.status_code == 422


@pytest.mark.parametrize(("latitude", "longitude"), [(91, 0), (0, 181), (-91, -181)])
def test_stop_coordinates_must_be_in_range(
    client: ApiClient,
    latitude: float,
    longitude: float,
) -> None:
    response = client.post(
        "/stops",
        json={
            "stop_id": "STOP-01",
            "name": "North Gate",
            "latitude": latitude,
            "longitude": longitude,
        },
    )
    assert response.status_code == 422


def test_student_requires_an_existing_pickup_stop(client: ApiClient) -> None:
    response = client.post(
        "/students",
        json={
            "student_id": "STU-01",
            "name": "Sample Student",
            "pickup_stop_id": "STOP-MISSING",
        },
    )
    assert response.status_code == 422
    assert "existing stop" in response.json()["detail"]


def test_duplicate_bus_id_returns_conflict(client: ApiClient) -> None:
    payload = {"bus_id": "BUS-01", "capacity": 40}
    assert client.post("/buses", json=payload).status_code == 201
    response = client.post("/buses", json=payload)
    assert response.status_code == 409


def test_missing_required_bus_fields_are_rejected(client: ApiClient) -> None:
    response = client.post("/buses", json={"bus_id": "BUS-01"})
    assert response.status_code == 422


def test_dashboard_stats_use_persisted_counts_and_leave_distance_unset(
    client: ApiClient,
) -> None:
    client.post("/buses", json={"bus_id": "BUS-01", "capacity": 40})
    client.post(
        "/stops",
        json={
            "stop_id": "STOP-01",
            "name": "North Gate",
            "latitude": 51.5,
            "longitude": -0.12,
            "assigned_bus_id": "BUS-01",
        },
    )
    client.post(
        "/students",
        json={
            "student_id": "STU-01",
            "name": "Sample Student",
            "pickup_stop_id": "STOP-01",
        },
    )

    response = client.get("/dashboard/stats")
    assert response.status_code == 200
    assert response.json() == {
        "total_available_buses": 1,
        "total_students": 1,
        "total_pickup_stops": 1,
        "total_estimated_distance_km": None,
        "assigned_stops": 0,
        "unassigned_stops": 1,
    }


def test_bus_crud_operations(client: ApiClient) -> None:
    assert client.post("/buses", json={"bus_id": "BUS-01", "capacity": 40}).status_code == 201
    assert client.get("/buses").json() == [{"bus_id": "BUS-01", "capacity": 40}]
    updated = client.put("/buses/BUS-01", json={"capacity": 32})
    assert updated.status_code == 200
    assert updated.json()["capacity"] == 32
    assert client.delete("/buses/BUS-01").status_code == 204
    assert client.get("/buses").json() == []


def test_referenced_pickup_stop_cannot_be_deleted(client: ApiClient) -> None:
    client.post(
        "/stops",
        json={
            "stop_id": "STOP-01",
            "name": "North Gate",
            "latitude": 51.5,
            "longitude": -0.12,
        },
    )
    client.post(
        "/students",
        json={
            "student_id": "STU-01",
            "name": "Sample Student",
            "pickup_stop_id": "STOP-01",
        },
    )
    response = client.delete("/stops/STOP-01")
    assert response.status_code == 409


def test_seed_route_compare_approval_and_export_flow(client: ApiClient) -> None:
    seeded = client.post("/scenarios/seed", json={"seed": 42, "scenario": "standard"})
    assert seeded.status_code == 200
    assert seeded.json()["students_seeded"] == 150
    assert seeded.json()["buses_seeded"] == 5

    baseline = client.post("/routes/baseline", json={})
    assert baseline.status_code == 201
    assert baseline.json()["plan_status"] == "feasible"
    assert baseline.json()["validation"]["valid"] is True
    assert len(baseline.json()["bus_routes"]) == 5

    optimised = client.post("/routes/optimise", json={})
    assert optimised.status_code == 201
    assert optimised.json()["plan_type"] == "optimised"
    assert optimised.json()["baseline_route_id"] == baseline.json()["route_id"]
    comparison = client.get("/routes/compare")
    assert comparison.status_code == 200
    assert comparison.json()["baseline"]["route_id"] == baseline.json()["route_id"]

    route_id = optimised.json()["route_id"]
    approval = client.post(
        f"/routes/{route_id}/approve",
        json={"coordinator_name": "Route Coordinator"},
    )
    assert approval.status_code == 200
    assert approval.json()["approved"] is True

    exported = client.get(f"/routes/{route_id}/export?format=csv")
    assert exported.status_code == 200
    assert "unassigned_reason" in exported.text

    assert client.put("/buses/SIM-BUS-001", json={"capacity": 31}).status_code == 200
    history = client.get("/routes/history")
    assert history.status_code == 200
    assert all(not plan["inputs_current"] for plan in history.json())
    assert client.post("/routes/optimise", json={}).status_code == 409
    assert client.get("/dashboard/stats").json()["total_estimated_distance_km"] is None
    refreshed_baseline = client.post("/routes/baseline", json={})
    assert refreshed_baseline.status_code == 201
    comparison = client.get("/routes/compare").json()
    assert comparison["baseline"]["route_id"] == refreshed_baseline.json()["route_id"]
    assert comparison["optimised"] is None


def test_student_csv_import_reports_invalid_rows_without_dropping_valid_ones(
    client: ApiClient,
) -> None:
    assert client.post("/scenarios/seed", json={"seed": 3}).status_code == 200
    csv_content = (
        b"student_id,name,pickup_stop_id\n"
        b"CSV-001,Valid Student,SIM-STOP-001\n"
        b"CSV-002,Missing Stop,STOP-UNKNOWN\n"
        b",Missing ID,SIM-STOP-001\n"
    )
    response = client.upload("/imports/students", "students.csv", csv_content)
    assert response.status_code == 200
    assert response.json()["total_rows"] == 3
    assert response.json()["inserted_rows"] == 1
    assert response.json()["rejected_rows"] == 2
    assert {error["row"] for error in response.json()["errors"]} == {3, 4}

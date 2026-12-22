import numpy as np
from numpy.typing import NDArray

from app.schemas.route_planning import Coordinate

EARTH_RADIUS_KM = 6371.0088


def haversine_distance_matrix(
    coordinates: list[Coordinate],
) -> NDArray[np.float64]:
    if not coordinates:
        return np.zeros((0, 0), dtype=np.float64)

    latitudes = np.radians(np.array([point.latitude for point in coordinates]))
    longitudes = np.radians(np.array([point.longitude for point in coordinates]))
    delta_lat = latitudes[:, None] - latitudes[None, :]
    delta_lon = longitudes[:, None] - longitudes[None, :]

    haversine = (
        np.sin(delta_lat / 2) ** 2
        + np.cos(latitudes[:, None])
        * np.cos(latitudes[None, :])
        * np.sin(delta_lon / 2) ** 2
    )
    haversine = np.clip(haversine, 0, 1)
    central_angle = 2 * np.arctan2(np.sqrt(haversine), np.sqrt(1 - haversine))
    return EARTH_RADIUS_KM * central_angle

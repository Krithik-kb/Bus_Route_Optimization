from pydantic import Field, model_validator

from app.schemas.common import RecordId, RecordSchema
from app.validators.geo import Latitude, Longitude


class StopCreate(RecordSchema):
    stop_id: RecordId
    name: str = Field(min_length=1, max_length=160)
    latitude: Latitude
    longitude: Longitude
    assigned_bus_id: RecordId | None = None


class StopUpdate(RecordSchema):
    name: str | None = Field(default=None, min_length=1, max_length=160)
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    assigned_bus_id: RecordId | None = None

    @model_validator(mode="after")
    def require_update_values(self) -> "StopUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null.")
        if "latitude" in self.model_fields_set and self.latitude is None:
            raise ValueError("latitude cannot be null.")
        if "longitude" in self.model_fields_set and self.longitude is None:
            raise ValueError("longitude cannot be null.")
        return self

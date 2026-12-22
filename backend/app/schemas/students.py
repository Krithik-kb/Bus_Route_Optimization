from pydantic import Field, model_validator

from app.schemas.common import RecordId, RecordSchema


class StudentCreate(RecordSchema):
    student_id: RecordId
    name: str = Field(min_length=1, max_length=120)
    pickup_stop_id: RecordId


class StudentUpdate(RecordSchema):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    pickup_stop_id: RecordId | None = None

    @model_validator(mode="after")
    def require_update_values(self) -> "StudentUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        if any(getattr(self, field) is None for field in self.model_fields_set):
            raise ValueError("Updated fields cannot be null.")
        return self

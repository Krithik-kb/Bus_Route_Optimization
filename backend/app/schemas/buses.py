from pydantic import Field

from app.schemas.common import RecordId, RecordSchema


class BusCreate(RecordSchema):
    bus_id: RecordId
    capacity: int = Field(gt=0, strict=True)


class BusUpdate(RecordSchema):
    capacity: int = Field(gt=0, strict=True)

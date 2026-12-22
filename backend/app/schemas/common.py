from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field


class RecordSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


RecordId = Annotated[
    str,
    Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$"),
]

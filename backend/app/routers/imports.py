from io import BytesIO
from pathlib import PurePath

import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import ValidationError

from app.database.connection import Database, get_database
from app.schemas.route_planning import CSVImportResult, CSVRowError
from app.schemas.students import StudentCreate
from app.services.errors import RecordConflict
from app.services.repository import create_record

router = APIRouter(prefix="/imports", tags=["imports"])
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_CSV_ROWS = 10_000
REQUIRED_COLUMNS = {"student_id", "name", "pickup_stop_id"}


@router.post("/students", response_model=CSVImportResult)
def import_students_csv(
    file: UploadFile = File(...),
    database: Database = Depends(get_database),
) -> CSVImportResult:
    if PurePath(file.filename or "").suffix.lower() != ".csv":
        raise HTTPException(status_code=422, detail="Upload a .csv file.")

    content = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="CSV upload exceeds the 5 MB limit.")

    try:
        frame = pd.read_csv(BytesIO(content), dtype=str, keep_default_na=False)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse CSV: {exc}") from exc

    missing_columns = sorted(REQUIRED_COLUMNS - set(frame.columns))
    if missing_columns:
        raise HTTPException(
            status_code=422,
            detail=f"CSV is missing required columns: {', '.join(missing_columns)}.",
        )
    if len(frame.index) > MAX_CSV_ROWS:
        raise HTTPException(status_code=413, detail="CSV exceeds the 10,000 row limit.")

    stop_ids = {
        record["stop_id"]
        for record in database["stops"].find({}, {"_id": 0, "stop_id": 1})
    }
    errors: list[CSVRowError] = []
    inserted = 0

    for index, row in frame.iterrows():
        line_number = int(index) + 2
        values = {column: str(row[column]) for column in REQUIRED_COLUMNS}
        try:
            student = StudentCreate.model_validate(values)
        except ValidationError as exc:
            errors.append(
                CSVRowError(
                    row=line_number,
                    student_id=values["student_id"] or None,
                    message="; ".join(
                        f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
                        for error in exc.errors()
                    ),
                )
            )
            continue

        if student.pickup_stop_id not in stop_ids:
            errors.append(
                CSVRowError(
                    row=line_number,
                    student_id=student.student_id,
                    message=f"Pickup stop {student.pickup_stop_id} does not exist.",
                )
            )
            continue

        try:
            create_record(database["students"], "student_id", student.model_dump())
        except RecordConflict:
            errors.append(
                CSVRowError(
                    row=line_number,
                    student_id=student.student_id,
                    message="A student with this ID already exists.",
                )
            )
            continue
        inserted += 1

    return CSVImportResult(
        total_rows=len(frame.index),
        inserted_rows=inserted,
        rejected_rows=len(errors),
        errors=errors,
    )

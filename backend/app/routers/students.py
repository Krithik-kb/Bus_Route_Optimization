from fastapi import APIRouter, Depends, HTTPException, Response, status
from app.database.connection import Database, get_database
from app.schemas.students import StudentCreate, StudentUpdate
from app.services.repository import create_record, delete_record, list_records, update_record

router = APIRouter(prefix="/students", tags=["students"])


def require_pickup_stop(database: Database, stop_id: str) -> None:
    if database["stops"].find_one({"stop_id": stop_id}, {"_id": 1}) is None:
        raise HTTPException(status_code=422, detail="pickup_stop_id does not reference an existing stop.")


@router.post("", response_model=StudentCreate, status_code=status.HTTP_201_CREATED)
def create_student(
    student: StudentCreate,
    database: Database = Depends(get_database),
) -> StudentCreate:
    require_pickup_stop(database, student.pickup_stop_id)
    record = create_record(database["students"], "student_id", student.model_dump())
    return StudentCreate.model_validate(record)


@router.get("", response_model=list[StudentCreate])
def get_students(database: Database = Depends(get_database)) -> list[StudentCreate]:
    return [
        StudentCreate.model_validate(item)
        for item in list_records(database["students"], "student_id")
    ]


@router.put("/{student_id}", response_model=StudentCreate)
def update_student(
    student_id: str,
    student: StudentUpdate,
    database: Database = Depends(get_database),
) -> StudentCreate:
    changes = student.model_dump(exclude_unset=True)
    if "pickup_stop_id" in changes:
        require_pickup_stop(database, changes["pickup_stop_id"])
    updated = update_record(database["students"], "student_id", student_id, changes)
    if updated is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    return StudentCreate.model_validate(updated)


@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(
    student_id: str,
    database: Database = Depends(get_database),
) -> Response:
    if not delete_record(database["students"], "student_id", student_id):
        raise HTTPException(status_code=404, detail="Student not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

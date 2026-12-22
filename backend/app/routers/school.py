from fastapi import APIRouter, Depends, HTTPException

from app.database.connection import Database, get_database
from app.schemas.route_planning import DepotInput, SchoolDepot

router = APIRouter(prefix="/school", tags=["school"])


@router.get("", response_model=SchoolDepot)
def get_school(database: Database = Depends(get_database)) -> SchoolDepot:
    school = database["schools"].find_one({"school_id": "primary"}, {"_id": 0})
    if school is None:
        raise HTTPException(status_code=404, detail="School/depot location is not configured.")
    return SchoolDepot.model_validate(school)


@router.put("", response_model=SchoolDepot)
def update_school(
    depot: DepotInput,
    database: Database = Depends(get_database),
) -> SchoolDepot:
    document = {
        "school_id": "primary",
        **depot.model_dump(),
        "simulated": False,
    }
    database["schools"].replace_one(
        {"school_id": "primary"},
        document,
        upsert=True,
    )
    return SchoolDepot.model_validate(document)

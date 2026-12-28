from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.business_dependencies import require_business_roles
from app.schemas.staff import StaffCreate, StaffRoleUpdate
from app.services.staff_service import (
    create_staff,
    get_business_staff,
    update_staff_role,
    deactivate_staff,
    reactivate_staff
)

router = APIRouter(
    prefix="/businesses",
    tags=["Staff Management"]
)


@router.post("/{business_id}/staff", status_code=status.HTTP_201_CREATED)
def add_staff(
    business_id: int,
    data: StaffCreate,
    business_access: dict = Depends(
        require_business_roles("owner")
    ),
    db: Session = Depends(get_db)
):
    try:
        return create_staff(data, business_id, db)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(error)
        )

@router.get("/{business_id}/staff")
def list_staff(
    business_id: int,
    business_access: dict = Depends(
        require_business_roles("owner")
    ),
    db: Session = Depends(get_db)
):
    return get_business_staff(business_id, db)

@router.patch("/{business_id}/staff/{user_id}/role")
def change_staff_role(
    business_id: int,
    user_id: int,
    data: StaffRoleUpdate,
    business_access: dict = Depends(
        require_business_roles("owner")
    ),
    db: Session = Depends(get_db)
):
    try:
        return update_staff_role(
            business_id,
            user_id,
            data.role,
            db
        )
    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

@router.patch("/{business_id}/staff/{user_id}/deactivate")
def deactivate_staff_member(
    business_id: int,
    user_id: int,
    business_access: dict = Depends(
        require_business_roles("owner")
    ),
    db: Session = Depends(get_db)
):
    try:
        return deactivate_staff(
            business_id,
            user_id,
            db
        )
    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

@router.patch("/{business_id}/staff/{user_id}/reactivate")
def reactivate_staff_endpoint(
    business_id: int,
    user_id: int,
    business_access: dict = Depends(require_business_roles("owner")),
    db: Session = Depends(get_db)
):
    try:
        return reactivate_staff(business_id, user_id, db)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
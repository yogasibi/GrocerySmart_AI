from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.auth import OwnerRegister, LoginRequest
from app.services.auth_service import register_owner, login_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register")
def owner_registration(
    data: OwnerRegister,
    db: Session = Depends(get_db)
):
    try:
        return register_owner(data, db)

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )

@router.post("/login")
def user_login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    try:
        return login_user(data, db)

    except ValueError as error:
        raise HTTPException(
            status_code=401,
            detail=str(error)
        )

@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "user_id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone,
        "is_active": current_user.is_active
    }
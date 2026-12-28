from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import User, Business, BusinessUser


def get_current_business(
    business_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find the user's membership in the requested business
    result = (
        db.query(BusinessUser, Business)
        .join(
            Business,
            Business.id == BusinessUser.business_id
        )
        .filter(
            BusinessUser.business_id == business_id,
            BusinessUser.user_id == current_user.id,
            BusinessUser.is_active.is_(True)
        )
        .first()
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this business"
        )

    membership, business = result

    if not business.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This business is inactive"
        )

    return {
        "business": business,
        "membership": membership,
        "current_user": current_user
    }

def require_business_roles(*allowed_roles):
    def role_checker(
        business_access: dict = Depends(get_current_business)
    ):
        membership = business_access["membership"]

        if membership.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions"
            )

        return business_access

    return role_checker
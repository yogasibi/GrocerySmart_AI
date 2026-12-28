from fastapi import APIRouter, Depends

from app.core.business_dependencies import (
    get_current_business,
    require_business_roles
)

router = APIRouter(
    prefix="/businesses",
    tags=["Businesses"]
)


@router.get("/{business_id}")
def get_business_profile(
    business_access: dict = Depends(get_current_business)
):
    business = business_access["business"]
    membership = business_access["membership"]

    return {
        "business_id": business.id,
        "business_name": business.name,
        "business_type": business.business_type,
        "role": membership.role,
        "is_active": business.is_active
    }


@router.get("/{business_id}/owner-dashboard")
def get_owner_dashboard(
    business_access: dict = Depends(
        require_business_roles("owner")
    )
):
    business = business_access["business"]

    return {
        "message": "Welcome to the owner dashboard",
        "business_id": business.id,
        "business_name": business.name,
        "role": business_access["membership"].role
    }

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.business_dependencies import require_business_roles
from app.core.dependencies import get_current_user
from app.services.inventory_service import get_low_stock_products, get_inventory_summary
from app.schemas.inventory import LowStockProductResponse
from app.models import User
from app.schemas.inventory import InventorySummaryResponse
from app.schemas.inventory import (
    StockAdjustment,
    InventoryMovementResponse
)

from app.services.inventory_service import (
    adjust_stock,
    get_stock_movements,
    get_inventory
)


router = APIRouter(tags=["Inventory"])


@router.post(
    "/businesses/{business_id}/products/{product_id}/stock-adjustment",
    status_code=status.HTTP_200_OK
)
def stock_adjustment_endpoint(
    business_id: int,
    product_id: int,
    data: StockAdjustment,
    business_access: dict = Depends(
        require_business_roles("owner", "manager")
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return adjust_stock(
        business_id,
        product_id,
        current_user.id,
        data,
        db
    )


@router.get(
    "/businesses/{business_id}/products/{product_id}/stock-history",
    response_model=list[InventoryMovementResponse]
)
def stock_history_endpoint(
    business_id: int,
    product_id: int,
    business_access: dict = Depends(
        require_business_roles("owner", "manager")
    ),
    db: Session = Depends(get_db)
):
    return get_stock_movements(business_id, product_id, db)


@router.get(
    "/businesses/{business_id}/inventory"
)
def get_inventory_endpoint(
    business_id: int,
    business_access: dict = Depends(
        require_business_roles("owner", "manager", "cashier")
    ),
    db: Session = Depends(get_db)
):
    return get_inventory(business_id, db)

@router.get(
    "/businesses/{business_id}/low-stock",
    response_model=list[LowStockProductResponse]
)
def low_stock_products(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_business_roles("owner", "manager")
    )
):
    return get_low_stock_products(business_id, db)


@router.get(
    "/businesses/{business_id}/inventory-summary",
    response_model=InventorySummaryResponse
)
def inventory_summary(
    business_access: dict = Depends(
        require_business_roles("owner", "manager")
    ),
    db: Session = Depends(get_db)
):
    business_id = business_access["business"].id

    return get_inventory_summary(business_id, db)
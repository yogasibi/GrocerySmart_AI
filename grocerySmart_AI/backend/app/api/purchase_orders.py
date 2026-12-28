
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session, selectinload
from app.schemas.purchase_order import PurchaseOrderReceive
from app.services.purchase_order_service import receive_purchase_order
from app.core.database import get_db
from app.core.business_dependencies import require_business_roles
from app.models.purchase_order import PurchaseOrder
from app.schemas.purchase_order import (
    PurchaseOrderCreate,
    PurchaseOrderResponse,
)
from app.services.purchase_order_service import get_purchase_order_by_id
from app.schemas.purchase_order import PurchaseOrderStatusUpdate
from app.services.purchase_order_service import update_purchase_order_status
from app.services.purchase_order_service import create_purchase_order


router = APIRouter(tags=["Purchase Orders"])


@router.post(
    "/businesses/{business_id}/purchase-orders",
    response_model=PurchaseOrderResponse,
    status_code=201,
)
def create_order(
    business_id: int,
    data: PurchaseOrderCreate,
    db: Session = Depends(get_db),
    business_access=Depends(require_business_roles("owner", "manager")),
):
    return create_purchase_order(
        db=db,
        business_id=business_id,
        user_id=business_access.user_id,
        data=data,
    )


@router.get(
    "/businesses/{business_id}/purchase-orders",
)
def list_purchase_orders(
    business_id: int,
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    order_status: str | None = Query(
        None,
        alias="status",
        pattern="^(draft|sent|partially_received|received|cancelled)$",
    ),
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager")
    ),
):
    query = select(PurchaseOrder).where(
        PurchaseOrder.business_id == business_id
    )

    if order_status:
        query = query.where(PurchaseOrder.status == order_status)

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    )

    orders = db.scalars(
        query.options(selectinload(PurchaseOrder.items))
        .order_by(PurchaseOrder.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": orders,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


@router.patch(
    "/businesses/{business_id}/purchase-orders/{order_id}/status",
    response_model=PurchaseOrderResponse,
)
def update_order_status(
    business_id: int,
    order_id: int,
    data: PurchaseOrderStatusUpdate,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager")
    ),
):
    return update_purchase_order_status(
        db=db,
        business_id=business_id,
        order_id=order_id,
        new_status=data.status,
    )


@router.post(
    "/businesses/{business_id}/purchase-orders/{order_id}/receive",
    response_model=PurchaseOrderResponse,
)
def receive_order(
    business_id: int,
    order_id: int,
    data: PurchaseOrderReceive,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager")
    ),
):
    return receive_purchase_order(
        db=db,
        business_id=business_id,
        order_id=order_id,
        user_id=business_access.user_id,
        received_items=data.items,
    )


@router.get(
    "/businesses/{business_id}/purchase-orders/{order_id}",
    response_model=PurchaseOrderResponse,
)
def get_purchase_order(
    business_id: int,
    order_id: int,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager")
    ),
):
    return get_purchase_order_by_id(
        db=db,
        business_id=business_id,
        order_id=order_id,
    )

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.business_dependencies import require_business_roles
from app.schemas.sale import SaleCreate, SaleResponse, SaleReceiptResponse
from app.services.sale_service import (
    create_sale, get_sales, get_sale_by_id,
    get_sales_summary, cancel_sale,
    get_sale_receipt
)


router = APIRouter(tags=["Sales & Billing"])


@router.post(
    "/businesses/{business_id}/sales",
    response_model=SaleResponse,
    status_code=201,
)
def create_business_sale(
    business_id: int,
    data: SaleCreate,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager", "cashier")
    ),
):
    return create_sale(
        db=db,
        business_id=business_id,
        user_id=business_access["current_user"].id,
        data=data,
    )

@router.get(
    "/businesses/{business_id}/sales",
)
def list_business_sales(
    business_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    invoice_number: str | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager", "cashier")
    ),
):
    return get_sales(
        db=db,
        business_id=business_id,
        page=page,
        page_size=page_size,
        invoice_number=invoice_number,
        status=status,
        start_date=start_date,
        end_date=end_date,
    )

@router.get(
    "/businesses/{business_id}/sales/{sale_id}",
    response_model=SaleResponse,
)
def get_business_sale(
    business_id: int,
    sale_id: int,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager", "cashier")
    ),
):
    return get_sale_by_id(
        db=db,
        business_id=business_id,
        sale_id=sale_id,
    )



@router.get("/businesses/{business_id}/sales-summary")
def business_sales_summary(
    business_id: int,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager")
    ),
):
    return get_sales_summary(
        db=db,
        business_id=business_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.patch(
    "/businesses/{business_id}/sales/{sale_id}/cancel",
    response_model=SaleResponse,
)
def cancel_business_sale(
    business_id: int,
    sale_id: int,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager")
    ),
):
    return cancel_sale(
        db=db,
        business_id=business_id,
        sale_id=sale_id,
        user_id=business_access["current_user"].id,
    )


@router.get(
    "/businesses/{business_id}/sales/{sale_id}/receipt",
    response_model=SaleReceiptResponse,
)
def get_business_sale_receipt(
    business_id: int,
    sale_id: int,
    db: Session = Depends(get_db),
    business_access=Depends(
        require_business_roles("owner", "manager", "cashier")
    ),
):
    return get_sale_receipt(
        db=db,
        business_id=business_id,
        sale_id=sale_id,
    )
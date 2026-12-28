from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.business_dependencies import require_business_roles
from app.schemas.supplier import (
    SupplierCreate,
    SupplierUpdate,
    SupplierResponse
)
from app.services.supplier_service import (
    create_supplier,
    get_suppliers,
    update_supplier,
    deactivate_supplier
)

router = APIRouter(tags=["Suppliers"])


@router.post(
    "/businesses/{business_id}/suppliers",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED
)
def create_supplier_endpoint(
    business_id: int,
    supplier_data: SupplierCreate,
    db: Session = Depends(get_db),
    access=Depends(require_business_roles("owner", "manager"))
):
    try:
        return create_supplier(db, business_id, supplier_data)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))


@router.get(
    "/businesses/{business_id}/suppliers",
    response_model=list[SupplierResponse]
)
def list_suppliers_endpoint(
    business_id: int,
    search: str | None = None,
    is_active: bool | None = Query(default=True),
    db: Session = Depends(get_db),
    access=Depends(
        require_business_roles("owner", "manager", "cashier")
    )
):
    return get_suppliers(db, business_id, search, is_active)


@router.patch(
    "/businesses/{business_id}/suppliers/{supplier_id}",
    response_model=SupplierResponse
)
def update_supplier_endpoint(
    business_id: int,
    supplier_id: int,
    supplier_data: SupplierUpdate,
    db: Session = Depends(get_db),
    access=Depends(require_business_roles("owner", "manager"))
):
    try:
        return update_supplier(
            db, business_id, supplier_id, supplier_data
        )
    except ValueError as error:
        status_code = (
            404 if str(error) == "Supplier not found" else 409
        )
        raise HTTPException(status_code=status_code, detail=str(error))


@router.patch(
    "/businesses/{business_id}/suppliers/{supplier_id}/deactivate",
    response_model=SupplierResponse
)
def deactivate_supplier_endpoint(
    business_id: int,
    supplier_id: int,
    db: Session = Depends(get_db),
    access=Depends(require_business_roles("owner", "manager"))
):
    try:
        return deactivate_supplier(db, business_id, supplier_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error))
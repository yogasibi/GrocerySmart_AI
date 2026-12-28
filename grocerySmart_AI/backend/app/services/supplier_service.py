from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.supplier import Supplier
from app.schemas.supplier import SupplierCreate, SupplierUpdate


def create_supplier(
    db: Session,
    business_id: int,
    supplier_data: SupplierCreate
):
    name = supplier_data.name.strip()

    existing_supplier = db.query(Supplier).filter(
        Supplier.business_id == business_id,
        func.lower(func.trim(Supplier.name)) == name.lower()
    ).first()

    if existing_supplier:
        raise ValueError("Supplier with this name already exists")

    supplier = Supplier(
        business_id=business_id,
        name=name,
        **supplier_data.model_dump(exclude={"name"})
    )

    db.add(supplier)
    db.commit()
    db.refresh(supplier)

    return supplier


def get_suppliers(
    db: Session,
    business_id: int,
    search: str | None = None,
    is_active: bool | None = True
):
    query = db.query(Supplier).filter(
        Supplier.business_id == business_id
    )

    if is_active is not None:
        query = query.filter(Supplier.is_active == is_active)

    if search:
        query = query.filter(
            Supplier.name.ilike(f"%{search.strip()}%")
        )

    return query.order_by(Supplier.id.desc()).all()


def update_supplier(
    db: Session,
    business_id: int,
    supplier_id: int,
    supplier_data: SupplierUpdate
):
    supplier = db.query(Supplier).filter(
        Supplier.id == supplier_id,
        Supplier.business_id == business_id
    ).first()

    if not supplier:
        raise ValueError("Supplier not found")

    update_data = supplier_data.model_dump(exclude_unset=True)

    if "name" in update_data:
        name = update_data["name"].strip()

        existing_supplier = db.query(Supplier).filter(
            Supplier.business_id == business_id,
            Supplier.id != supplier_id,
            func.lower(func.trim(Supplier.name)) == name.lower()
        ).first()

        if existing_supplier:
            raise ValueError("Supplier with this name already exists")

        update_data["name"] = name

    for key, value in update_data.items():
        setattr(supplier, key, value)

    db.commit()
    db.refresh(supplier)

    return supplier


def deactivate_supplier(
    db: Session,
    business_id: int,
    supplier_id: int
):
    supplier = db.query(Supplier).filter(
        Supplier.id == supplier_id,
        Supplier.business_id == business_id
    ).first()

    if not supplier:
        raise ValueError("Supplier not found")

    supplier.is_active = False

    db.commit()
    db.refresh(supplier)

    return supplier

from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models.business import Business
from app.models.sale import Sale, SaleItem
from app.models.product import Product,  Product
from app.models.inventory_movement import InventoryMovement
from app.schemas.sale import SaleCreate
from datetime import datetime
from sqlalchemy import select, func

MONEY_PLACES = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)


def create_sale(
    db: Session,
    business_id: int,
    user_id: int,
    data: SaleCreate,
):
    try:
        product_ids = [item.product_id for item in data.items]

        if len(product_ids) != len(set(product_ids)):
            raise HTTPException(
                status_code=400,
                detail="Duplicate products are not allowed",
            )

        # Lock products to prevent concurrent stock deductions.
        products = db.scalars(
            select(Product)
            .where(
                Product.id.in_(product_ids),
                Product.business_id == business_id,
                Product.is_active.is_(True),
            )
            .order_by(Product.id)
            .with_for_update()
        ).all()

        products_by_id = {product.id: product for product in products}

        if len(products_by_id) != len(product_ids):
            raise HTTPException(
                status_code=400,
                detail="One or more products are invalid or inactive",
            )

        subtotal = Decimal("0.00")
        tax_amount = Decimal("0.00")
        sale_items = []
        stock_updates = []

        # Calculate billing and validate stock first.
        for requested_item in data.items:
            product = products_by_id[requested_item.product_id]
            quantity = requested_item.quantity

            if product.stock_quantity < quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {product.name}",
                )

            line_subtotal = money(product.selling_price * quantity)

            line_tax = money(
                line_subtotal * product.tax_percentage / Decimal("100")
            )

            line_total = line_subtotal + line_tax

            subtotal += line_subtotal
            tax_amount += line_tax

            sale_items.append(SaleItem(
                product_id=product.id,
                product_name=product.name,
                quantity=quantity,
                unit_price=product.selling_price,
                tax_percentage=product.tax_percentage,
                line_total=line_total,
            ))

            stock_updates.append((product, quantity))

        subtotal = money(subtotal)
        tax_amount = money(tax_amount)
        discount_amount = money(data.discount_amount)

        if discount_amount > subtotal + tax_amount:
            raise HTTPException(
                status_code=400,
                detail="Discount cannot exceed the bill amount",
            )

        total_amount = money(
            subtotal + tax_amount - discount_amount
        )

        # Generate invoice number.
        invoice_number = (
            f"INV-{business_id}-{uuid4().hex[:10].upper()}"
        )

        sale = Sale(
            business_id=business_id,
            invoice_number=invoice_number,
            subtotal=subtotal,
            tax_amount=tax_amount,
            discount_amount=discount_amount,
            total_amount=total_amount,
            payment_method=data.payment_method,
            status="completed",
            created_by=user_id,
            items=sale_items,
        )

        db.add(sale)
        db.flush()

        # Deduct stock and create inventory audit records.
        for product, quantity in stock_updates:
            stock_before = product.stock_quantity
            stock_after = stock_before - quantity

            product.stock_quantity = stock_after

            db.add(
                InventoryMovement(
                    business_id=business_id,
                    product_id=product.id,
                    movement_type="sale",
                    quantity_change=-quantity,
                    stock_before=stock_before,
                    stock_after=stock_after,
                    reason=f"Sale invoice {invoice_number}",
                    created_by=user_id,
                )
            )

        db.commit()

        return db.scalar(
            select(Sale)
            .options(selectinload(Sale.items))
            .where(
                Sale.id == sale.id,
                Sale.business_id == business_id,
            )
        )

    except Exception:
        db.rollback()
        raise

def get_sales(
    db: Session,
    business_id: int,
    page: int = 1,
    page_size: int = 20,
    invoice_number: str | None = None,
    status: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
):
    query = select(Sale).where(
        Sale.business_id == business_id
    )

    if invoice_number:
        query = query.where(
            Sale.invoice_number.ilike(f"%{invoice_number}%")
        )

    if status:
        query = query.where(Sale.status == status)

    if start_date:
        query = query.where(Sale.created_at >= start_date)

    if end_date:
        query = query.where(Sale.created_at <= end_date)

    total = db.scalar(
        select(func.count()).select_from(query.subquery())
    )

    sales = db.scalars(
        query
        .options(selectinload(Sale.items))
        .order_by(Sale.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "items": sales,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
    }


def get_sale_by_id(
    db: Session,
    business_id: int,
    sale_id: int,
):
    sale = db.scalar(
        select(Sale)
        .options(selectinload(Sale.items))
        .where(
            Sale.id == sale_id,
            Sale.business_id == business_id,
        )
    )

    if not sale:
        raise HTTPException(
            status_code=404,
            detail="Sale not found",
        )

    return sale


def get_sales_summary(
    db: Session,
    business_id: int,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
):
    query = select(Sale).where(
        Sale.business_id == business_id,
        Sale.status == "completed",
    )

    if start_date:
        query = query.where(Sale.created_at >= start_date)

    if end_date:
        query = query.where(Sale.created_at <= end_date)

    summary = db.execute(
        select(
            func.count(Sale.id).label("total_sales"),
            func.coalesce(func.sum(Sale.subtotal), 0).label("subtotal"),
            func.coalesce(func.sum(Sale.tax_amount), 0).label("tax_amount"),
            func.coalesce(func.sum(Sale.discount_amount), 0).label("discount_amount"),
            func.coalesce(func.sum(Sale.total_amount), 0).label("total_revenue"),
        ).where(
            Sale.id.in_(query.with_only_columns(Sale.id))
        )
    ).mappings().one()

    payment_rows = db.execute(
        select(
            Sale.payment_method,
            func.count(Sale.id).label("count"),
            func.coalesce(func.sum(Sale.total_amount), 0).label("amount"),
        )
        .where(
            Sale.id.in_(query.with_only_columns(Sale.id))
        )
        .group_by(Sale.payment_method)
    ).mappings().all()

    return {
        **dict(summary),
        "payment_breakdown": [
            dict(row) for row in payment_rows
        ],
    }


def get_sale_receipt(
    db: Session,
    business_id: int,
    sale_id: int,
):
    sale = get_sale_by_id(
        db=db,
        business_id=business_id,
        sale_id=sale_id,
    )

    business = db.scalar(
        select(Business).where(
            Business.id == business_id,
            Business.is_active.is_(True),
        )
    )

    if not business:
        raise HTTPException(
            status_code=404,
            detail="Business not found",
        )

    return {
        "business": business,
        "sale": sale,
    }



def cancel_sale(
    db: Session,
    business_id: int,
    sale_id: int,
    user_id: int,
):
    sale = db.scalar(
        select(Sale)
        .options(selectinload(Sale.items))
        .where(
            Sale.id == sale_id,
            Sale.business_id == business_id,
        )
        .with_for_update()
    )

    if not sale:
        raise HTTPException(
            status_code=404,
            detail="Sale not found",
        )

    if sale.status != "completed":
        raise HTTPException(
            status_code=400,
            detail="Only completed sales can be cancelled",
        )

    try:
        for item in sale.items:
            product = db.scalar(
                select(Product)
                .where(
                    Product.id == item.product_id,
                    Product.business_id == business_id,
                )
                .with_for_update()
            )

            if not product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {item.product_id} not found",
                )

            stock_before = product.stock_quantity
            product.stock_quantity += item.quantity

            movement = InventoryMovement(
                business_id=business_id,
                product_id=product.id,
                movement_type="sale_cancelled",
                quantity_change=item.quantity,
                stock_before=stock_before,
                stock_after=product.stock_quantity,
                reason=f"Cancelled invoice {sale.invoice_number}",
                created_by=user_id,
            )

            db.add(movement)

        sale.status = "cancelled"

        db.commit()
        db.refresh(sale)

        return sale

    except Exception:
        db.rollback()
        raise

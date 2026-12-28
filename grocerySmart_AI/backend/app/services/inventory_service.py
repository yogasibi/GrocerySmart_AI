
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from app.models import Product, InventoryMovement
from app.schemas.inventory import StockAdjustment
from sqlalchemy import case

def adjust_stock(
    business_id: int,
    product_id: int,
    user_id: int,
    data: StockAdjustment,
    db: Session
):
    try:
        # Lock the product row to prevent concurrent stock updates
        product = (
            db.query(Product)
            .filter(
                Product.id == product_id,
                Product.business_id == business_id,
                Product.is_active.is_(True)
            )
            .with_for_update()
            .first()
        )

        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active product not found"
            )

        stock_before = product.stock_quantity
        quantity = data.quantity

        if data.operation == "add":
            stock_after = stock_before + quantity
            movement_type = "stock_add"
            quantity_change = quantity

        else:
            if quantity > stock_before:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Insufficient stock"
                )

            stock_after = stock_before - quantity
            movement_type = "stock_remove"
            quantity_change = -quantity

        # Update product stock
        product.stock_quantity = stock_after

        # Create stock movement history
        movement = InventoryMovement(
            business_id=business_id,
            product_id=product_id,
            movement_type=movement_type,
            quantity_change=quantity_change,
            stock_before=stock_before,
            stock_after=stock_after,
            reason=data.reason.strip(),
            created_by=user_id
        )

        db.add(movement)

        # Save both changes together
        db.commit()
        db.refresh(product)
        db.refresh(movement)

        return {
            "product_id": product.id,
            "product_name": product.name,
            "stock_quantity": product.stock_quantity,
            "unit": product.unit,
            "movement": movement
        }

    except Exception:
        db.rollback()
        raise


def get_stock_movements(
    business_id: int,
    product_id: int,
    db: Session
):
    product = (
        db.query(Product)
        .filter(
            Product.id == product_id,
            Product.business_id == business_id
        )
        .first()
    )

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found"
        )

    return (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.business_id == business_id,
            InventoryMovement.product_id == product_id
        )
        .order_by(InventoryMovement.id.desc())
        .all()
    )


def get_inventory(business_id: int, db: Session):
    return (
        db.query(Product)
        .filter(Product.business_id == business_id)
        .order_by(Product.id.desc())
        .all()
    )

def get_low_stock_products(business_id: int, db: Session):
    products = (
        db.query(Product)
        .filter(
            Product.business_id == business_id,
            Product.is_active.is_(True),
            Product.stock_quantity <= Product.reorder_level
        )
        .order_by(Product.stock_quantity.asc())
        .all()
    )

    results = []

    for product in products:
        results.append({
            "id": product.id,
            "name": product.name,
            "sku": product.sku,
            "stock_quantity": product.stock_quantity,
            "reorder_level": product.reorder_level,
            "unit": product.unit,
            "status": (
                "out_of_stock"
                if product.stock_quantity == 0
                else "low_stock"
            )
        })

    return results

def get_inventory_summary(business_id: int, db: Session):
    products = (
        db.query(Product)
        .filter(
            Product.business_id == business_id,
            Product.is_active.is_(True)
        )
        .all()
    )

    total_products = len(products)

    in_stock_products = sum(
        1 for p in products if p.stock_quantity > 0
    )

    low_stock_products = sum(
        1 for p in products
        if 0 < p.stock_quantity <= p.reorder_level
    )

    out_of_stock_products = sum(
        1 for p in products if p.stock_quantity == 0
    )

    total_cost_value = sum(
        (p.stock_quantity * p.cost_price for p in products),
        Decimal("0")
    )

    total_selling_value = sum(
        (p.stock_quantity * p.selling_price for p in products),
        Decimal("0")
    )

    return {
        "total_products": total_products,
        "in_stock_products": in_stock_products,
        "low_stock_products": low_stock_products,
        "out_of_stock_products": out_of_stock_products,
        "total_cost_value": total_cost_value,
        "total_selling_value": total_selling_value
    }
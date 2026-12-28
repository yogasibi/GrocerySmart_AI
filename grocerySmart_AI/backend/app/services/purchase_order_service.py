
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from sqlalchemy import func
from app.models.inventory_movement import InventoryMovement
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.purchase_order import PurchaseOrder, PurchaseOrderItem
from app.models.supplier import Supplier
from app.models.product import Product
from app.schemas.purchase_order import PurchaseOrderCreate



MONEY_PLACES = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_PLACES, rounding=ROUND_HALF_UP)


def create_purchase_order(
    db: Session,
    business_id: int,
    user_id: int,
    data: PurchaseOrderCreate,
):
    try:
        # 1. Validate supplier belongs to this business and is active.
        supplier = db.scalar(
            select(Supplier).where(
                Supplier.id == data.supplier_id,
                Supplier.business_id == business_id,
                Supplier.is_active.is_(True),
            )
        )

        if not supplier:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active supplier not found",
            )

        # 2. Load and validate all products.
        product_ids = [item.product_id for item in data.items]

        products = db.scalars(
            select(Product).where(
                Product.id.in_(product_ids),
                Product.business_id == business_id,
                Product.is_active.is_(True),
            )
        ).all()

        products_by_id = {product.id: product for product in products}

        if len(products_by_id) != len(product_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more products are invalid or inactive",
            )

        # 3. Calculate order amounts.
        subtotal = Decimal("0.00")
        tax_amount = Decimal("0.00")
        order_items = []

        for item in data.items:
            line_subtotal = money(item.quantity_ordered * item.unit_cost)

            line_tax = money(
                line_subtotal * item.tax_percentage / Decimal("100")
            )

            line_total = line_subtotal + line_tax

            subtotal += line_subtotal
            tax_amount += line_tax

            order_items.append(
                PurchaseOrderItem(
                    product_id=item.product_id,
                    quantity_ordered=item.quantity_ordered,
                    quantity_received=Decimal("0"),
                    unit_cost=item.unit_cost,
                    tax_percentage=item.tax_percentage,
                    line_total=line_total,
                )
            )

        subtotal = money(subtotal)
        tax_amount = money(tax_amount)
        total_amount = money(subtotal + tax_amount)

        # 4. Generate a unique order number on the server.
        order_number = (
            f"PO-{business_id}-{uuid4().hex[:10].upper()}"
        )

        # 5. Create the purchase order.
        purchase_order = PurchaseOrder(
            business_id=business_id,
            supplier_id=data.supplier_id,
            order_number=order_number,
            status="draft",
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            notes=data.notes,
            created_by=user_id,
            items=order_items,
        )

        db.add(purchase_order)
        db.commit()

        # Reload with items for the response.
        return db.scalar(
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.items))
            .where(
                PurchaseOrder.id == purchase_order.id,
                PurchaseOrder.business_id == business_id,
            )
        )

    except Exception:
        db.rollback()
        raise



def update_purchase_order_status(
    db: Session,
    business_id: int,
    order_id: int,
    new_status: str,
):
    try:
        order = db.scalar(
            select(PurchaseOrder)
            .where(
                PurchaseOrder.id == order_id,
                PurchaseOrder.business_id == business_id,
            )
            .with_for_update()
        )

        if not order:
            raise HTTPException(
                status_code=404,
                detail="Purchase order not found",
            )

        if new_status not in ("sent", "cancelled"):
            raise HTTPException(
                status_code=400,
                detail="Only sent or cancelled status can be set manually",
            )

        if order.status not in ("draft", "sent"):
            raise HTTPException(
                status_code=400,
                detail=f"Cannot change status from {order.status}",
            )

        if new_status == "sent" and order.status != "draft":
            raise HTTPException(
                status_code=400,
                detail="Only draft orders can be sent",
            )

        if new_status == "cancelled":
            received_quantity = db.scalar(
                select(func.count())
                .select_from(PurchaseOrderItem)
                .where(
                    PurchaseOrderItem.purchase_order_id == order_id,
                    PurchaseOrderItem.quantity_received > 0,
                )
            )

            if received_quantity:
                raise HTTPException(
                    status_code=400,
                    detail="Cannot cancel an order after goods have been received",
                )

        order.status = new_status
        db.commit()

        return db.scalar(
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.items))
            .where(
                PurchaseOrder.id == order_id,
                PurchaseOrder.business_id == business_id,
            )
        )

    except Exception:
        db.rollback()
        raise


def receive_purchase_order(
    db: Session,
    business_id: int,
    order_id: int,
    user_id: int,
    received_items: list,
):
    try:
        order = db.scalar(
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.items))
            .where(
                PurchaseOrder.id == order_id,
                PurchaseOrder.business_id == business_id,
            )
            .with_for_update()
        )

        if not order:
            raise HTTPException(404, "Purchase order not found")

        if order.status not in ("sent", "partially_received"):
            raise HTTPException(
                400,
                "Only sent or partially received orders can receive goods",
            )

        # Reject duplicate item IDs in one receipt.
        item_ids = [item.item_id for item in received_items]
        if len(item_ids) != len(set(item_ids)):
            raise HTTPException(400, "Duplicate order items are not allowed")

        order_items = {item.id: item for item in order.items}

        # Validate the entire receipt before changing stock.
        validated_items = []

        for received in received_items:
            order_item = order_items.get(received.item_id)

            if not order_item:
                raise HTTPException(
                    400,
                    f"Invalid purchase order item: {received.item_id}",
                )

            remaining = (
                order_item.quantity_ordered - order_item.quantity_received
            )

            if received.quantity_received > remaining:
                raise HTTPException(
                    400,
                    f"Received quantity exceeds remaining quantity for item {received.item_id}",
                )

            product = db.scalar(
                select(Product)
                .where(
                    Product.id == order_item.product_id,
                    Product.business_id == business_id,
                )
                .with_for_update()
            )

            if not product:
                raise HTTPException(404, "Product not found")

            validated_items.append(
                (order_item, product, received.quantity_received)
            )

        # Apply receipt and record inventory audit history.
        for order_item, product, quantity in validated_items:
            stock_before = product.stock_quantity
            stock_after = stock_before + quantity

            product.stock_quantity = stock_after
            order_item.quantity_received += quantity

            db.add(
                InventoryMovement(
                    business_id=business_id,
                    product_id=product.id,
                    movement_type="purchase_received",
                    quantity_change=quantity,
                    stock_before=stock_before,
                    stock_after=stock_after,
                    reason=f"Purchase order {order.order_number}",
                    created_by=user_id,
                )
            )

        # Determine status from cumulative received quantities.
        all_received = all(
            item.quantity_received == item.quantity_ordered
            for item in order.items
        )

        order.status = "received" if all_received else "partially_received"

        db.commit()

        return db.scalar(
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.items))
            .where(
                PurchaseOrder.id == order_id,
                PurchaseOrder.business_id == business_id,
            )
        )

    except Exception:
        db.rollback()
        raise


def get_purchase_order_by_id(
    db: Session,
    business_id: int,
    order_id: int,
):
    order = db.scalar(
        select(PurchaseOrder)
        .options(selectinload(PurchaseOrder.items))
        .where(
            PurchaseOrder.id == order_id,
            PurchaseOrder.business_id == business_id,
        )
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail="Purchase order not found",
        )

    return order

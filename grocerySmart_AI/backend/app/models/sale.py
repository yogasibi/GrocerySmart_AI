
from datetime import datetime
from decimal import Decimal
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Numeric,
    CheckConstraint,
    UniqueConstraint,
    Index,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Sale(Base):
    __tablename__ = "sales"

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "invoice_number",
            name="uq_sales_business_invoice",
        ),
        CheckConstraint(
            "status IN ('completed', 'cancelled', 'refunded')",
            name="ck_sales_status",
        ),
        CheckConstraint(
            "payment_method IN ('cash', 'upi', 'card')",
            name="ck_sales_payment_method",
        ),
        Index("ix_sales_business_created_at", "business_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False,
    )

    invoice_number: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    discount_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=0, server_default="0", nullable=False
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )

    payment_method: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(20), default="completed", server_default="completed",
        nullable=False,
    )

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    items: Mapped[list["SaleItem"]] = relationship(
        back_populates="sale",
        cascade="all, delete-orphan",
    )


class SaleItem(Base):
    __tablename__ = "sale_items"

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sale_item_quantity"),
        CheckConstraint("unit_price >= 0", name="ck_sale_item_unit_price"),
        CheckConstraint("tax_percentage >= 0 AND tax_percentage <= 100",
                        name="ck_sale_item_tax_percentage"),
        Index("ix_sale_items_sale_id", "sale_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    sale_id: Mapped[int] = mapped_column(
        ForeignKey("sales.id", ondelete="CASCADE"),
        nullable=False,
    )

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False,
    )
    product_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )

    quantity: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), nullable=False
    )

    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )

    tax_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
    sale: Mapped["Sale"] = relationship(
        back_populates="items"
    )


def cancel_sale(
    db: Session,
    business_id: int,
    sale_id: int,
    user_id: int,
):
    try:
        # Lock the sale to prevent concurrent cancellation.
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
            raise HTTPException(404, "Sale not found")

        if sale.status != "completed":
            raise HTTPException(
                400,
                "Only completed sales can be cancelled",
            )

        product_ids = sorted({
            item.product_id for item in sale.items
        })

        # Lock products in a consistent order.
        products = db.scalars(
            select(Product)
            .where(
                Product.id.in_(product_ids),
                Product.business_id == business_id,
            )
            .order_by(Product.id)
            .with_for_update()
        ).all()

        products_by_id = {
            product.id: product for product in products
        }

        if len(products_by_id) != len(product_ids):
            raise HTTPException(
                400,
                "One or more sale products could not be found",
            )

        # Restore stock and record audit movements.
        for item in sale.items:
            product = products_by_id[item.product_id]

            stock_before = product.stock_quantity
            stock_after = stock_before + item.quantity

            product.stock_quantity = stock_after

            db.add(
                InventoryMovement(
                    business_id=business_id,
                    product_id=product.id,
                    movement_type="sale_cancelled",
                    quantity_change=item.quantity,
                    stock_before=stock_before,
                    stock_after=stock_after,
                    reason=f"Cancellation of invoice {sale.invoice_number}",
                    created_by=user_id,
                )
            )

        sale.status = "cancelled"

        db.commit()

        return db.scalar(
            select(Sale)
            .options(selectinload(Sale.items))
            .where(
                Sale.id == sale_id,
                Sale.business_id == business_id,
            )
        )

    except Exception:
        db.rollback()
        raise
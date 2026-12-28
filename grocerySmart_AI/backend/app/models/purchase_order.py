from datetime import datetime
from decimal import Decimal
from sqlalchemy import (
    String,
    Integer,
    DateTime,
    ForeignKey,
    Numeric,
    Text,
    CheckConstraint,
    UniqueConstraint,
    Index,
    func
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    __table_args__ = (
        UniqueConstraint(
            "business_id",
            "order_number",
            name="uq_purchase_order_business_number"
        ),
        CheckConstraint(
            "status IN ('draft', 'sent', 'partially_received', "
            "'received', 'cancelled')",
            name="ck_purchase_order_status"
        ),
        Index("ix_purchase_orders_business_id", "business_id"),
    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    business_id: Mapped[int] = mapped_column(
        ForeignKey("businesses.id", ondelete="CASCADE"),
        nullable=False
    )

    supplier_id: Mapped[int] = mapped_column(
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False
    )

    order_number: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="draft", server_default="draft",
        nullable=False
    )

    subtotal: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=0, nullable=False
    )

    tax_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=0, nullable=False
    )

    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=0, nullable=False
    )

    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )

    items: Mapped[list["PurchaseOrderItem"]] = relationship(
        back_populates="purchase_order",
        cascade="all, delete-orphan"
    )

class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    __table_args__ = (
        UniqueConstraint(
            "purchase_order_id",
            "product_id",
            name="uq_purchase_order_product"
        ),
        CheckConstraint(
            "quantity_ordered > 0",
            name="ck_po_item_quantity_ordered"
        ),
        CheckConstraint(
            "quantity_received >= 0 AND "
            "quantity_received <= quantity_ordered",
            name="ck_po_item_quantity_received"
        ),
        CheckConstraint(
            "unit_cost >= 0",
            name="ck_po_item_unit_cost"
        ),

    )

    id: Mapped[int] = mapped_column(
        Integer, primary_key=True, index=True
    )

    purchase_order: Mapped["PurchaseOrder"] = relationship(
        back_populates="items"
    )

    purchase_order_id: Mapped[int] = mapped_column(
        ForeignKey("purchase_orders.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"),
        nullable=False
    )

    quantity_ordered: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), nullable=False
    )

    quantity_received: Mapped[Decimal] = mapped_column(
        Numeric(10, 3), default=0, server_default="0",
        nullable=False
    )

    unit_cost: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )

    tax_percentage: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=0, server_default="0",
        nullable=False
    )

    line_total: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
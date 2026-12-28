from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PurchaseOrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity_ordered: Decimal = Field(gt=0)
    unit_cost: Decimal = Field(ge=0)
    tax_percentage: Decimal = Field(default=0, ge=0, le=100)


class PurchaseOrderCreate(BaseModel):
    supplier_id: int = Field(gt=0)
    notes: str | None = Field(default=None, max_length=1000)
    items: list[PurchaseOrderItemCreate] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_products(self):
        product_ids = [item.product_id for item in self.items]

        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Duplicate products are not allowed")

        return self


class PurchaseOrderUpdate(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


class PurchaseOrderItemResponse(BaseModel):
    id: int
    product_id: int
    quantity_ordered: Decimal
    quantity_received: Decimal
    unit_cost: Decimal
    tax_percentage: Decimal
    line_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class PurchaseOrderResponse(BaseModel):
    id: int
    business_id: int
    supplier_id: int
    order_number: str
    status: str
    subtotal: Decimal
    tax_amount: Decimal
    total_amount: Decimal
    notes: str | None
    created_by: int
    created_at: datetime
    updated_at: datetime
    items: list[PurchaseOrderItemResponse]

    model_config = ConfigDict(from_attributes=True)


class PurchaseOrderReceiveItem(BaseModel):
    item_id: int = Field(gt=0)
    quantity_received: Decimal = Field(gt=0)


class PurchaseOrderReceive(BaseModel):
    items: list[PurchaseOrderReceiveItem] = Field(min_length=1)


class PurchaseOrderStatusUpdate(BaseModel):
    status: Literal["sent", "cancelled"]
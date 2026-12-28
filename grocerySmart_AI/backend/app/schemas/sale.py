from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SaleItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: Decimal = Field(gt=0)


class SaleCreate(BaseModel):
    payment_method: Literal["cash", "upi", "card"]
    discount_amount: Decimal = Field(default=0, ge=0)
    items: list[SaleItemCreate] = Field(min_length=1)


class SaleItemResponse(BaseModel):
    id: int
    product_id: int
    product_name: str | None = None
    quantity: Decimal
    unit_price: Decimal
    tax_percentage: Decimal
    line_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class SaleResponse(BaseModel):
    id: int
    business_id: int
    invoice_number: str
    subtotal: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    payment_method: str
    status: str
    created_by: int
    created_at: datetime
    items: list[SaleItemResponse]

    model_config = ConfigDict(from_attributes=True)

class ReceiptBusinessResponse(BaseModel):
    name: str
    phone: str
    email: str | None = None
    address: str | None = None
    city: str | None = None


class SaleReceiptResponse(BaseModel):
    business: ReceiptBusinessResponse
    sale: SaleResponse
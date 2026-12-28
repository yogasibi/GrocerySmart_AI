
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

class StockAdjustment(BaseModel):
    operation: Literal["add", "remove"]

    quantity: Decimal = Field(gt=0)

    reason: str = Field(
        min_length=3,
        max_length=255
    )


class InventoryMovementResponse(BaseModel):
    id: int
    business_id: int
    product_id: int
    movement_type: str
    quantity_change: Decimal
    stock_before: Decimal
    stock_after: Decimal
    reason: str | None
    created_by: int

    model_config = {"from_attributes": True}


class StockResponse(BaseModel):
    product_id: int
    product_name: str
    stock_quantity: Decimal
    unit: str
    is_active: bool

    model_config = {"from_attributes": True}

class LowStockProductResponse(BaseModel):
    id: int
    name: str
    sku: str
    stock_quantity: Decimal
    reorder_level: Decimal
    unit: str
    status: str

class InventorySummaryResponse(BaseModel):
    total_products: int
    in_stock_products: int
    low_stock_products: int
    out_of_stock_products: int
    total_cost_value: Decimal
    total_selling_value: Decimal
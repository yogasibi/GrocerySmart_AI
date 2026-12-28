from pydantic import BaseModel, EmailStr, Field
from typing import Literal


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8)
    role: Literal["manager", "cashier"]


class StaffResponse(BaseModel):
    user_id: int
    full_name: str
    email: EmailStr
    phone: str | None
    role: str
    is_active: bool


class StaffRoleUpdate(BaseModel):
    role: Literal["manager", "cashier"]
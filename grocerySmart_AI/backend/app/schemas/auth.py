from pydantic import BaseModel, EmailStr, Field


class OwnerRegister(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8)

    business_name: str = Field(min_length=2, max_length=150)
    business_type: str = "grocery_store"
    address: str | None = None
    city: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
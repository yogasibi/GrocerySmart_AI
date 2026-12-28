from sqlalchemy.orm import Session

from app.models import Business, User, BusinessUser
from app.core.security import hash_password
from app.core.jwt import create_access_token
from app.schemas.auth import OwnerRegister
from app.core.security import verify_password
from app.models import Business

def register_owner(data: OwnerRegister, db: Session):

    existing_user = db.query(User).filter(
        User.email == data.email
    ).first()

    if existing_user:
        raise ValueError("Email already registered")

    try:
        business = Business(
            name=data.business_name,
            business_type=data.business_type,
            phone=data.phone,
            address=data.address,
            city=data.city
        )

        db.add(business)
        db.flush()

        user = User(
            full_name=data.full_name,
            email=data.email,
            phone=data.phone,
            hashed_password=hash_password(data.password)
        )

        db.add(user)
        db.flush()

        membership = BusinessUser(
            business_id=business.id,
            user_id=user.id,
            role="owner"
        )

        db.add(membership)
        db.commit()

        return {
            "access_token": create_access_token(user.id),
            "token_type": "bearer",
            "user_id": user.id,
            "business_id": business.id,
            "role": "owner"
        }

    except Exception:
        db.rollback()
        raise

def login_user(data, db: Session):

    user = db.query(User).filter(
        User.email == data.email
    ).first()

    if not user or not verify_password(
        data.password,
        user.hashed_password
    ):
        raise ValueError("Invalid email or password")

    if not user.is_active:
        raise ValueError("User account is inactive")

    memberships = (
        db.query(BusinessUser, Business)
        .join(Business, Business.id == BusinessUser.business_id)
        .filter(
            BusinessUser.user_id == user.id,
            Business.is_active.is_(True),
            BusinessUser.is_active.is_(True)
        )
        .all()
    )

    if not memberships:
        raise ValueError("No active business membership found")

    return {
        "access_token": create_access_token(user.id),
        "token_type": "bearer",
        "user_id": user.id,
        "businesses": [
            {
                "business_id": membership.business_id,
                "business_name": business.name,
                "role": membership.role
            }
            for membership, business in memberships
        ]
    }
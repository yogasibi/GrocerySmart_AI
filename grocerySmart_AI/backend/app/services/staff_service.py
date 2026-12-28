from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import User, BusinessUser
from app.schemas.staff import StaffCreate
from app.core.security import hash_password


def create_staff(data: StaffCreate, business_id: int, db: Session):

    try:
        # Check whether the email already exists
        user = db.query(User).filter(
            User.email == data.email
        ).first()

        if not user:
            # Create a new user
            user = User(
                full_name=data.full_name,
                email=data.email,
                phone=data.phone,
                hashed_password=hash_password(data.password)
            )

            db.add(user)
            db.flush()

        else:
            # Existing account cannot be assigned a duplicate membership
            existing_membership = db.query(BusinessUser).filter(
                BusinessUser.business_id == business_id,
                BusinessUser.user_id == user.id
            ).first()

            if existing_membership:
                raise ValueError(
                    "User already belongs to this business"
                )

        # Add business membership
        membership = BusinessUser(
            business_id=business_id,
            user_id=user.id,
            role=data.role
        )

        db.add(membership)
        db.commit()
        db.refresh(user)

        return {
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": membership.role,
            "is_active": user.is_active
        }

    except Exception:
        db.rollback()
        raise

def get_business_staff(business_id: int, db: Session):

    staff_members = (
        db.query(BusinessUser, User)
        .join(User, User.id == BusinessUser.user_id)
        .filter(
            BusinessUser.business_id == business_id,
            BusinessUser.role.in_(["manager", "cashier"])
        )
        .order_by(User.id)
        .all()
    )

    return [
        {
            "user_id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "role": membership.role,
            "is_active": membership.is_active
        }
        for membership, user in staff_members
    ]

def update_staff_role(
    business_id: int,
    user_id: int,
    new_role: str,
    db: Session
):
    membership = db.query(BusinessUser).filter(
        BusinessUser.business_id == business_id,
        BusinessUser.user_id == user_id
    ).first()

    if not membership:
        raise ValueError("Staff member not found")

    if membership.role not in ["manager", "cashier"]:
        raise ValueError("Cannot change this user's role")

    membership.role = new_role

    db.commit()
    db.refresh(membership)

    return {
        "user_id": membership.user_id,
        "business_id": membership.business_id,
        "role": membership.role
    }

def deactivate_staff(
    business_id: int,
    user_id: int,
    db: Session
):
    membership = db.query(BusinessUser).filter(
        BusinessUser.business_id == business_id,
        BusinessUser.user_id == user_id
    ).first()

    if not membership:
        raise ValueError("Staff member not found")

    if membership.role not in ["manager", "cashier"]:
        raise ValueError("Cannot deactivate a business owner")

    if not membership.is_active:
        raise ValueError("Staff member is already inactive")

    membership.is_active = False

    db.commit()

    return {
        "user_id": membership.user_id,
        "business_id": membership.business_id,
        "role": membership.role,
        "is_active": membership.is_active
    }

def reactivate_staff(business_id: int, user_id: int, db: Session):
    membership = (
        db.query(BusinessUser)
        .filter(
            BusinessUser.business_id == business_id,
            BusinessUser.user_id == user_id
        )
        .first()
    )

    if not membership:
        raise ValueError("Staff member not found")

    if membership.role == "owner":
        raise ValueError("Owner membership cannot be reactivated as staff")

    if membership.is_active:
        raise ValueError("Staff member is already active")

    membership.is_active = True

    try:
        db.commit()
        db.refresh(membership)
    except Exception:
        db.rollback()
        raise

    return {
        "user_id": membership.user_id,
        "role": membership.role,
        "is_active": membership.is_active,
        "message": "Staff member reactivated successfully"
    }
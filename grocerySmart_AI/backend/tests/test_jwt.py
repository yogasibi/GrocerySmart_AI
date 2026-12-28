import jwt

from app.core.jwt import create_access_token
from app.core.config import settings


def test_create_access_token():
    token = create_access_token(user_id=1)

    payload = jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM]
    )

    assert payload["sub"] == "1"
    assert "exp" in payload
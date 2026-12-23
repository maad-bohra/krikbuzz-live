import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db.database import get_db
from app.models.user import User

bearer = HTTPBearer(auto_error=False)


def unauthorized(code: str, message: str) -> HTTPException:
    return HTTPException(401, {"error": code, "message": message})


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise unauthorized("not_authenticated", "Please log in.")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise unauthorized("token_expired", "Your session has expired.")
    except jwt.InvalidTokenError:
        raise unauthorized("invalid_token", "Invalid login token.")
    user = db.get(User, int(payload["sub"]))
    if user is None or user.token_version != payload["ver"]:
        raise unauthorized("invalid_token", "Please log in again.")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(403, {"error": "forbidden", "message": "Admin access required."})
    return user

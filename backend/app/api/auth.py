from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import current_user, unauthorized
from app.core.security import create_token, hash_password, verify_password
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])
TAKEN = {"error": "account_exists", "message": "Username or email is already registered."}


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    username, email = body.username.lower(), body.email.lower()
    if db.scalar(select(User.id).where(or_(User.username == username, User.email == email))):
        raise HTTPException(409, TAKEN)
    user = User(username=username, email=email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # two identical sign-ups at the same moment
        db.rollback()
        raise HTTPException(409, TAKEN)
    return user


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise unauthorized("invalid_credentials", "Incorrect email or password.")
    return TokenOut(access_token=create_token(user.id, user.token_version), user=user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/logout", status_code=204)
def logout(user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.token_version += 1  # revokes every token issued to this user
    db.commit()

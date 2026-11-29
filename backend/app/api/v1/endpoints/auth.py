"""
Authentication endpoints — register, login, get current user.
"""
import secrets
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, Response, status, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.session import get_db
from app.core.security import (
    hash_password,
    authenticate_user,
    create_access_token,
    get_current_user,
)
from app.models.user import User, UserRole
from app.schemas.auth import UserRegister, UserLogin, Token, UserOut, UserProfile
from app.core.config import settings
import structlog

router = APIRouter()
logger = structlog.get_logger()


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new citizen account",
)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    # Check uniqueness
    existing = db.query(User).filter(
        (User.email == payload.email.lower()) | (User.username == payload.username.lower())
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already registered",
        )

    user = User(
        email=payload.email.lower(),
        username=payload.username.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.citizen,
    )
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already registered",
        )

    logger.info("user.registered", user_id=str(user.id), email=user.email)
    return user


@router.post(
    "/login",
    response_model=Token,
    summary="Login and set httpOnly session cookie + CSRF token",
)
def login(payload: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = authenticate_user(db, payload.email, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    # Update last login
    user.last_login = datetime.now(timezone.utc)
    db.commit()

    expire_seconds = settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
    token = create_access_token(
        data={"sub": str(user.id), "role": user.role.value},
        expires_delta=timedelta(seconds=expire_seconds),
    )
    csrf_token = secrets.token_urlsafe(32)
    is_prod = settings.APP_ENV == "production"

    response.set_cookie(
        key="nwip_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        path="/",
        max_age=expire_seconds,
    )
    response.set_cookie(
        key="nwip_csrf",
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=is_prod,
        path="/",
        max_age=expire_seconds,
    )
    logger.info("user.login", user_id=str(user.id), role=user.role.value)
    return Token(access_token=token, token_type="bearer", expires_in=expire_seconds)


@router.get(
    "/csrf-token",
    summary="Issue a fresh CSRF token cookie",
)
def get_csrf_token(response: Response):
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        key="nwip_csrf",
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=(settings.APP_ENV == "production"),
        path="/",
    )
    return {"csrf_token": csrf_token}


@router.get(
    "/me",
    response_model=UserProfile,
    summary="Get the currently authenticated user",
)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.post(
    "/logout",
    summary="Logout and clear session cookies",
)
def logout(response: Response, current_user: User = Depends(get_current_user)):
    response.delete_cookie("nwip_token", path="/")
    response.delete_cookie("nwip_csrf", path="/")
    logger.info("user.logout", user_id=str(current_user.id))
    return {"message": "Logged out successfully."}

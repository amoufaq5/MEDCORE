"""Authentication routes — register, login, refresh, logout."""

from pydantic import BaseModel, EmailStr, field_validator

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.middleware.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    hash_password,
    verify_password,
)
from backend.app.data.database import get_db
from backend.app.data.models.patient import User, UserType
from backend.app.data.session_manager import (
    invalidate_refresh_token,
    store_refresh_token,
    validate_refresh_token,
)
from backend.app.utils.validators import validate_password_strength

router = APIRouter(prefix="/v1/auth", tags=["auth"])


# ── Schemas ────────────────────────────────────────────────────────────────


class RegisterRequest(BaseModel):
    email: str
    password: str
    user_type: str = "patient"

    @field_validator("user_type")
    @classmethod
    def validate_user_type(cls, v: str) -> str:
        valid = {e.value for e in UserType}
        if v not in valid:
            raise ValueError(f"user_type must be one of {valid}")
        return v


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user_id: str
    user_type: str


class UserResponse(BaseModel):
    id: str
    email: str
    user_type: str
    is_active: bool


# ── Routes ─────────────────────────────────────────────────────────────────


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Create a new user account."""
    # Validate password
    errors = validate_password_strength(body.password)
    if errors:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="; ".join(errors))

    # Check existing user
    result = await db.execute(select(User).where(User.email == body.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    # Create user
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        user_type=UserType(body.user_type),
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)

    access_token = create_access_token(user.id, user.user_type.value)
    refresh_token = create_refresh_token(user.id)
    await store_refresh_token(user.id, refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        user_type=user.user_type.value,
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate and return JWT tokens."""
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    access_token = create_access_token(user.id, user.user_type.value)
    refresh_token = create_refresh_token(user.id)
    await store_refresh_token(user.id, refresh_token)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        user_type=user.user_type.value,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Exchange refresh token for new access token."""
    payload = decode_token(body.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Not a refresh token")

    user_id = payload.get("sub")
    if not await validate_refresh_token(user_id, body.refresh_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token invalid or expired")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    # Rotate tokens
    await invalidate_refresh_token(user_id, body.refresh_token)
    access_token = create_access_token(user.id, user.user_type.value)
    new_refresh = create_refresh_token(user.id)
    await store_refresh_token(user.id, new_refresh)

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        user_id=user.id,
        user_type=user.user_type.value,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(body: RefreshRequest, user: User = Depends(get_current_user)):
    """Invalidate refresh token."""
    await invalidate_refresh_token(user.id, body.refresh_token)


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)):
    """Return current user profile."""
    return UserResponse(id=user.id, email=user.email, user_type=user.user_type.value, is_active=user.is_active)

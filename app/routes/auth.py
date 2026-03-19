"""
Auth endpoints.

    POST /api/v1/auth/register   - create a user (public signup)
    POST /api/v1/auth/token      - OAuth2 password flow → JWT
    GET  /api/v1/auth/me         - who am I? (requires Bearer token)
"""
import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.schemas import Token, UserCreate, UserOut
from app.security import (
    CurrentUser,
    create_access_token,
    hash_password,
    verify_password,
)
from app.storage import get_user, load_users, save_users, users_lock

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
)
def register(payload: UserCreate):
    """
    Public signup. Newly registered users are never admins —
    the only way to become admin is via the seeded account.
    """
    # Hash outside the lock — Argon2 is deliberately slow (~100ms) and
    # there's no reason to serialise other requests behind it.
    hashed = hash_password(payload.password)

    with users_lock:
        users = load_users()

        if payload.username in users:
            # 409 Conflict is more precise than 400 here — the request
            # is well-formed, it just collides with existing state.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already registered",
            )

        user = {
            "id": str(uuid.uuid4()),
            "username": payload.username,
            "hashed_password": hashed,
            "is_admin": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        users[payload.username] = user
        save_users(users)

    # response_model=UserOut strips hashed_password from the response
    return user


@router.post("/token", response_model=Token)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
):
    """
    OAuth2 password grant. Accepts `application/x-www-form-urlencoded`
    with `username` and `password` fields — this is what the Swagger UI
    "Authorize" button sends, and what most OAuth2 clients expect.
    """
    user = get_user(form_data.username)

    # Verify the password even when the user doesn't exist, against a
    # dummy hash. This keeps response timing constant so attackers can't
    # enumerate valid usernames by measuring latency (Argon2 is slow
    # enough that the difference would otherwise be trivially observable).
    dummy = "$argon2id$v=19$m=65536,t=3,p=4$" + "A" * 22 + "$" + "A" * 43
    hashed = user["hashed_password"] if user else dummy
    password_ok = verify_password(form_data.password, hashed)

    if not user or not password_ok:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(subject=user["username"])
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def read_me(current_user: CurrentUser):
    """Return the authenticated user. Useful for frontends to hydrate state."""
    return current_user

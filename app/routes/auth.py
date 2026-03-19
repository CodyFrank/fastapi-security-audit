import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm

from app.auth import authenticate_user, create_access_token, get_password_hash
from app.deps import get_current_user
from app.rate_limit import login_rate_limiter
from app.schemas import Token, UserCreate, UserOut
from app.storage import update_users


router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserCreate):
    normalized_username = payload.username.strip().lower()

    def create_user(users):
        if any(user["username"].lower() == normalized_username for user in users):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already registered",
            )

        user = {
            "id": str(uuid.uuid4()),
            "username": normalized_username,
            "password_hash": get_password_hash(payload.password),
            "role": "admin" if not users else "reporter",
            "is_active": True,
        }
        users.append(user)
        return user

    return update_users(create_user)


@router.post("/token", response_model=Token)
def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    client_host = request.client.host if request.client is not None else "unknown"
    rate_limit_key = f"{client_host}:{form_data.username.strip().lower()}"
    login_rate_limiter.check(rate_limit_key)

    user = authenticate_user(form_data.username, form_data.password)
    if user is None:
        login_rate_limiter.record_failure(rate_limit_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    login_rate_limiter.reset(rate_limit_key)

    access_token = create_access_token(
        user_id=user["id"],
        username=user["username"],
        role=user["role"],
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.get("/me", response_model=UserOut)
def read_current_user(current_user=Depends(get_current_user)):
    return current_user

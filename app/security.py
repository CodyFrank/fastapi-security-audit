"""
Security primitives: password hashing, JWT issuance/verification,
and the FastAPI dependency that turns a Bearer token into a user dict.

Design notes
------------
- Argon2id via passlib. OWASP-recommended; memory-hard → resists GPU cracking.
- HS256 JWTs. Symmetric is fine for a single-service API. Swap ALGORITHM
  in config.py to RS256 and provide a keypair if you later need to share
  verification with other services.
- `get_current_user` re-checks the user store on every request. This means
  deleting a user immediately revokes their access even though the JWT
  itself is still cryptographically valid — a pragmatic revocation story
  without a token denylist.
"""
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext

from app.config import ACCESS_TOKEN_EXPIRE_MINUTES, ALGORITHM, SECRET_KEY
from app.storage import get_user

# --- Password hashing -----------------------------------------------------

_pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(plain: str) -> str:
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd_context.verify(plain, hashed)


# --- JWT ------------------------------------------------------------------

def create_access_token(
    subject: str,
    extra_claims: dict[str, Any] | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """
    Mint a signed JWT.

    `subject` becomes the `sub` claim (the username). `iat` and `exp`
    are always set; PyJWT validates `exp` automatically on decode.
    """
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": expire,
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """
    Verify signature + expiry and return the claims dict.

    Raises jwt.InvalidTokenError (or subclass) on any failure —
    callers should catch the base class.
    """
    # `algorithms` is a whitelist: prevents alg=none / algorithm-confusion
    # attacks even if an attacker crafts a token header claiming a
    # different algorithm.
    return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])


# --- FastAPI dependency ---------------------------------------------------

# tokenUrl is relative so it works regardless of deploy prefix; this also
# wires up the "Authorize" button in the /docs Swagger UI.
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/v1/auth/token")

_CREDENTIALS_EXC = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    token: Annotated[str, Depends(_oauth2_scheme)],
) -> dict:
    """
    Resolve Bearer token → user dict. Use via `Depends(get_current_user)`.

    Deliberately returns the SAME generic 401 for every failure mode
    (bad signature, expired, missing sub, deleted user) so attackers
    can't distinguish "valid-but-expired" from "forged".
    """
    try:
        payload = decode_access_token(token)
    except jwt.InvalidTokenError:
        raise _CREDENTIALS_EXC

    username = payload.get("sub")
    if not username:
        raise _CREDENTIALS_EXC

    user = get_user(username)
    if user is None:
        # Token is valid but user was deleted → treat as revoked.
        raise _CREDENTIALS_EXC

    return user


# Type alias for route signatures: `current_user: CurrentUser`
CurrentUser = Annotated[dict, Depends(get_current_user)]

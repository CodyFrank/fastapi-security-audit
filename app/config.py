"""
Application configuration.

All secrets are sourced from environment variables. A `.env` file is
loaded automatically (python-dotenv is already a dependency and
`.env` is already in `.gitignore`).

Required in production:
    SECRET_KEY          - JWT signing key. Generate with:
                          python -c "import secrets; print(secrets.token_hex(32))"

Optional:
    ACCESS_TOKEN_EXPIRE_MINUTES - default 30
    ADMIN_USERNAME              - seeded admin username (default "admin")
    ADMIN_PASSWORD              - seeded admin password. If unset, admin
                                  seeding is SKIPPED (fail-safe).
"""
import os
import secrets
import warnings

from dotenv import load_dotenv

load_dotenv()


def _get_secret_key() -> str:
    key = os.getenv("SECRET_KEY")
    if key:
        return key
    # Dev fallback: ephemeral key. Tokens will be invalidated on every
    # restart, which is the correct fail-safe behaviour when no key is
    # configured. Warn loudly so this never silently reaches production.
    warnings.warn(
        "SECRET_KEY is not set — using an ephemeral key. "
        "All tokens will be invalidated on restart. "
        "Set SECRET_KEY in your environment for production.",
        RuntimeWarning,
        stacklevel=2,
    )
    return secrets.token_hex(32)


SECRET_KEY: str = _get_secret_key()
ALGORITHM: str = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
)

# Seeded admin (optional — only created if ADMIN_PASSWORD is set)
ADMIN_USERNAME: str = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD: str | None = os.getenv("ADMIN_PASSWORD")

# --- CORS -----------------------------------------------------------------
# Comma-separated list of origins permitted to call this API from a browser.
# Origins must match EXACTLY — scheme + host + port.
#   Dev:  ALLOWED_ORIGINS=http://localhost:3000,http://localhost:5173
#   Prod: ALLOWED_ORIGINS=https://app.yourdomain.com
# Default covers common local frontend dev servers (CRA, Vite).
_raw_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://localhost:5173",
)
ALLOWED_ORIGINS: list[str] = [
    o.strip() for o in _raw_origins.split(",") if o.strip()
]

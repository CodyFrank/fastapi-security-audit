import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import ADMIN_PASSWORD, ADMIN_USERNAME, ALLOWED_ORIGINS
from app.middleware.timing import timing_middleware
from app.routes.auth import router as auth_router
from app.routes.issues import router as issues_router
from app.security import hash_password
from app.storage import load_users, save_users

log = logging.getLogger("uvicorn")


def _seed_admin() -> None:
    """
    Create the seeded admin on startup if ADMIN_PASSWORD is configured.

    Idempotent: if the admin already exists we leave it untouched so
    password changes made at runtime aren't reverted on restart.
    """
    if not ADMIN_PASSWORD:
        log.info("ADMIN_PASSWORD not set — skipping admin seed")
        return

    users = load_users()
    if ADMIN_USERNAME in users:
        log.info("Admin user '%s' already exists — skipping seed", ADMIN_USERNAME)
        return

    users[ADMIN_USERNAME] = {
        "id": str(uuid.uuid4()),
        "username": ADMIN_USERNAME,
        "hashed_password": hash_password(ADMIN_PASSWORD),
        "is_admin": True,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    save_users(users)
    log.info("Seeded admin user '%s'", ADMIN_USERNAME)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _seed_admin()
    yield


app = FastAPI(
    title="Issue Tracker API",
    version="0.1.0",
    description="A mini production-style API built with FastAPI",
    lifespan=lifespan,
)

app.middleware("http")(timing_middleware)

# CORS — explicit allowlist, no wildcard.
#
# allow_credentials is False because this API uses Bearer tokens, not
# cookies. The Authorization header is NOT a "credential" in CORS terms
# (credentials = cookies, TLS client certs, HTTP Basic auth). Setting this
# to False means Starlette will never reflect arbitrary Origin headers,
# closing the origin-reflection hole even if someone later adds "*" to
# ALLOWED_ORIGINS by mistake.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=600,
)


@app.get("/api/v1/health")
def health_check():
    return {"status": "ok"}


app.include_router(auth_router)
app.include_router(issues_router)

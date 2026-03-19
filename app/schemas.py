from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field


class IssuePriority(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class IssueStatus(str, Enum):
    open = "open"
    in_progress = "in_progress"
    closed = "closed"


class IssueCreate(BaseModel):
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=5, max_length=2000)
    priority: IssuePriority = IssuePriority.medium


class IssueUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=100)
    description: Optional[str] = Field(
        default=None, min_length=5, max_length=2000)
    priority: Optional[IssuePriority] = None
    status: Optional[IssueStatus] = None


class IssueOut(BaseModel):
    id: str
    title: str
    description: str
    priority: IssuePriority
    status: IssueStatus


# --- Auth -----------------------------------------------------------------

class UserCreate(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=32,
        pattern=r"^[a-zA-Z0-9_-]+$",
        description="Alphanumeric, underscore, hyphen only",
    )
    password: str = Field(
        min_length=8,
        max_length=128,
        description="Plaintext password (hashed server-side with Argon2)",
    )


class UserOut(BaseModel):
    """Public user representation — NEVER includes hashed_password."""
    id: str
    username: str
    is_admin: bool
    created_at: str


class Token(BaseModel):
    """OAuth2-compatible token response (RFC 6749 §5.1)."""
    access_token: str
    token_type: str = "bearer"

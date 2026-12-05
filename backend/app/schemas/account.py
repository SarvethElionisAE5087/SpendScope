"""Account deletion (T-402, docs/API_DOCUMENTATION.md §3.4a)."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.auth import Password


class DeleteAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password: Password


class DeletionScheduled(BaseModel):
    purge_after: datetime
    detail: str

"""The signed-in user's income sources (T-202, docs/API_DOCUMENTATION.md §3.5b).

Another user's source ID answers 404, exactly like one that does not exist.
"""

import uuid

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.income_sources import (
    IncomeSourceCreate,
    IncomeSourceList,
    IncomeSourceRead,
    IncomeSourceUpdate,
)
from app.services import income_source_service

router = APIRouter(
    prefix="/income-sources",
    tags=["income sources"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("")
def list_income_sources(user: CurrentUser, db: DbSession) -> IncomeSourceList:
    """Live sources, active ones first."""
    sources = income_source_service.list_sources(db, user.id)
    return IncomeSourceList(items=[IncomeSourceRead.from_source(s) for s in sources])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_income_source(
    body: IncomeSourceCreate, user: CurrentUser, db: DbSession
) -> IncomeSourceRead:
    source = income_source_service.create_source(
        db,
        user.id,
        name=body.name,
        kind=body.kind,
        expected_amount=body.expected_amount,
        expected_frequency=body.expected_frequency,
        pay_day=body.pay_day,
    )
    return IncomeSourceRead.from_source(source)


@router.patch("/{source_id}")
def update_income_source(
    source_id: uuid.UUID, body: IncomeSourceUpdate, user: CurrentUser, db: DbSession
) -> IncomeSourceRead:
    """Only the fields sent change; `null` clears an optional field."""
    source = income_source_service.update_source(
        db, user.id, source_id, body.model_dump(exclude_unset=True)
    )
    return IncomeSourceRead.from_source(source)


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income_source(source_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    income_source_service.delete_source(db, user.id, source_id)

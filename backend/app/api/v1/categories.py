"""The signed-in user's categories (T-201, docs/API_DOCUMENTATION.md §3.5a).

Every route acts on the authenticated user's own categories; another user's category ID
answers 404, exactly like one that does not exist.
"""

import uuid

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.categories import (
    CategoryCreate,
    CategoryKind,
    CategoryList,
    CategoryRead,
    CategoryUpdate,
)
from app.services import category_service

router = APIRouter(
    prefix="/categories",
    tags=["categories"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


@router.get("")
def list_categories(
    user: CurrentUser,
    db: DbSession,
    kind: CategoryKind | None = None,
    include_archived: bool = Query(default=False),
) -> CategoryList:
    """Live categories in display order. Archived ones only with `include_archived=true`."""
    categories = category_service.list_categories(
        db, user.id, kind=kind, include_archived=include_archived
    )
    return CategoryList(items=[CategoryRead.from_category(c) for c in categories])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_category(body: CategoryCreate, user: CurrentUser, db: DbSession) -> CategoryRead:
    category = category_service.create_category(
        db,
        user.id,
        name=body.name,
        kind=body.kind,
        parent_id=body.parent_id,
        icon=body.icon,
        color=body.color,
    )
    return CategoryRead.from_category(category)


@router.patch("/{category_id}")
def update_category(
    category_id: uuid.UUID, body: CategoryUpdate, user: CurrentUser, db: DbSession
) -> CategoryRead:
    """Rename, change the icon or colour, archive or reorder; only the fields sent change."""
    category = category_service.update_category(
        db, user.id, category_id, body.model_dump(exclude_unset=True)
    )
    return CategoryRead.from_category(category)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Delete an unused category; a category in use answers 409 `category_in_use`."""
    category_service.delete_category(db, user.id, category_id)

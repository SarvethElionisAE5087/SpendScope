"""Request and response bodies for /api/v1/categories (T-201, docs/API_DOCUMENTATION.md §3.5a)."""

import uuid
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import Category
from app.schemas.common import CategoryName, HexColor, IconName

CategoryKind = Literal["expense", "income"]
SortOrder = Annotated[int, Field(ge=0, le=10_000)]


class CategoryRead(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    # The top-level category this one belongs to, or null.
    parent_id: uuid.UUID | None
    icon: str | None
    color: str | None
    # A copy of the default set (decision D-04); editable like any other.
    is_default: bool
    # Hidden from pickers but kept, with its history.
    is_archived: bool
    sort_order: int

    @classmethod
    def from_category(cls, category: Category) -> "CategoryRead":
        return cls(
            id=category.id,
            name=category.name,
            kind=category.kind,
            parent_id=category.parent_id,
            icon=category.icon,
            color=category.color,
            is_default=category.is_default,
            is_archived=category.is_archived,
            sort_order=category.sort_order,
        )


class CategoryList(BaseModel):
    items: list[CategoryRead]


class CategoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: CategoryName
    kind: CategoryKind
    # Makes this a sub-category of one of the user's top-level categories of the same kind.
    parent_id: uuid.UUID | None = None
    icon: IconName | None = None
    color: HexColor | None = None


class CategoryUpdate(BaseModel):
    """Partial update: rename, change the icon or colour, archive or reorder.

    The kind and the parent cannot change: transactions and budgets rely on them. `null`
    clears the icon or colour; the other fields can be changed but not cleared.
    """

    model_config = ConfigDict(extra="forbid")

    name: CategoryName | None = None
    icon: IconName | None = None
    color: HexColor | None = None
    is_archived: bool | None = None
    sort_order: SortOrder | None = None

    @field_validator("name", "is_archived", "sort_order")
    @classmethod
    def _cannot_be_cleared(cls, value: object) -> object:
        # Runs only for fields present in the request, so omitting them is fine.
        if value is None:
            raise ValueError("can be changed but not cleared")
        return value

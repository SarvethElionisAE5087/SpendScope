"""Categories (docs/DATABASE.md §4.6): the default set (T-107) and managing them (T-201).

Each user gets their own copies of the defaults (decision D-04): there are no shared rows,
and users can rename, recolour or archive the defaults like any category they create.

Rules the database does not enforce are checked here:
- A sub-category's parent is a live, unarchived, top-level category of the same kind, so a
  category is never counted twice in totals (one level of sub-categories, decision D-25).
- A category that is still used cannot be deleted: the user archives it instead, nothing is
  archived automatically (decision D-24). "Used" means it has live sub-categories,
  transactions or budgets.
"""

import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.models import Category
from app.repositories import category_repository

_NAME_UNIQUE_INDEX = "categories_user_id_kind_name_uq"


@dataclass(frozen=True)
class DefaultCategory:
    name: str
    # Material icon name; the app maps it to an icon.
    icon: str
    # "#RRGGBB" in upper case.
    color: str


# The India-tuned default set from docs/DATABASE.md §4.6 (decisions D-04, D-15), in display
# order with "Other" last. The names must match that list; a test checks it.
DEFAULT_EXPENSE_CATEGORIES = (
    DefaultCategory("Food & Dining", "restaurant", "#F4511E"),
    DefaultCategory("Groceries", "shopping_cart", "#4CAF50"),
    DefaultCategory("Transport", "directions_bus", "#1E88E5"),
    DefaultCategory("Fuel", "local_gas_station", "#6D4C41"),
    DefaultCategory("Housing/Rent", "home", "#5E35B1"),
    DefaultCategory("Utilities", "bolt", "#F9A825"),
    DefaultCategory("Mobile & Internet", "smartphone", "#00ACC1"),
    DefaultCategory("Shopping", "shopping_bag", "#D81B60"),
    DefaultCategory("Health", "local_hospital", "#E53935"),
    DefaultCategory("Education", "school", "#3949AB"),
    DefaultCategory("Entertainment", "movie", "#8E24AA"),
    DefaultCategory("Travel", "flight", "#039BE5"),
    DefaultCategory("Personal Care", "spa", "#EC407A"),
    DefaultCategory("Insurance", "shield", "#00897B"),
    DefaultCategory("EMI/Loans", "account_balance", "#546E7A"),
    DefaultCategory("Gifts & Donations", "volunteer_activism", "#C0CA33"),
    DefaultCategory("Fees & Charges", "receipt_long", "#757575"),
    DefaultCategory("Other", "category", "#9E9E9E"),
)
DEFAULT_INCOME_CATEGORIES = (
    DefaultCategory("Salary", "payments", "#43A047"),
    DefaultCategory("Freelance", "laptop", "#1E88E5"),
    DefaultCategory("Business", "storefront", "#FB8C00"),
    DefaultCategory("Interest", "savings", "#00897B"),
    DefaultCategory("Refund", "currency_exchange", "#5E35B1"),
    DefaultCategory("Gift", "redeem", "#D81B60"),
    DefaultCategory("Other", "category", "#9E9E9E"),
)
DEFAULT_CATEGORIES_BY_KIND = {
    "expense": DEFAULT_EXPENSE_CATEGORIES,
    "income": DEFAULT_INCOME_CATEGORIES,
}


def create_default_categories(db: Session, user_id: uuid.UUID) -> list[Category]:
    """Give a new user their own copy of the default categories. The caller commits."""
    categories = [
        Category(
            user_id=user_id,
            kind=kind,
            name=default.name,
            icon=default.icon,
            color=default.color,
            is_default=True,
            sort_order=position,
        )
        for kind, defaults in DEFAULT_CATEGORIES_BY_KIND.items()
        for position, default in enumerate(defaults)
    ]
    category_repository.add_all(db, categories)
    return categories


def _not_found() -> NotFoundError:
    # Also for other users' categories, so their IDs reveal nothing (docs/DATABASE.md §3).
    return NotFoundError("Category not found.")


def _duplicate_name(kind: str) -> ConflictError:
    return ConflictError(
        f"You already have an {kind} category with this name.", code="duplicate_category"
    )


def _invalid_parent(message: str) -> ValidationFailedError:
    return ValidationFailedError(message, errors=[{"field": "parent_id", "message": message}])


def _flush_or_duplicate(db: Session, kind: str) -> None:
    """Write pending changes; a name clash found by the database becomes a 409."""
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        if _NAME_UNIQUE_INDEX in str(exc.orig):
            raise _duplicate_name(kind) from exc
        raise


def get_category(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> Category:
    category = category_repository.get(db, user_id, category_id)
    if category is None:
        raise _not_found()
    return category


def list_categories(
    db: Session, user_id: uuid.UUID, *, kind: str | None, include_archived: bool
) -> list[Category]:
    return category_repository.list_for_user(
        db, user_id, kind=kind, include_archived=include_archived
    )


def create_category(
    db: Session,
    user_id: uuid.UUID,
    *,
    name: str,
    kind: str,
    parent_id: uuid.UUID | None,
    icon: str | None,
    color: str | None,
) -> Category:
    if parent_id is not None:
        parent = category_repository.get(db, user_id, parent_id)
        if parent is None:
            raise _invalid_parent("Choose one of your categories as the parent.")
        if parent.kind != kind:
            raise _invalid_parent("A sub-category must have the same kind as its parent.")
        if parent.parent_id is not None:
            raise _invalid_parent("A sub-category cannot have sub-categories of its own.")
        if parent.is_archived:
            raise _invalid_parent("The parent category is archived.")
    if category_repository.name_taken(db, user_id, kind, name):
        raise _duplicate_name(kind)

    category = Category(
        user_id=user_id,
        name=name,
        kind=kind,
        parent_id=parent_id,
        icon=icon,
        color=color,
        sort_order=category_repository.next_sort_order(db, user_id, kind),
    )
    db.add(category)
    _flush_or_duplicate(db, kind)
    db.commit()
    return category


# Fields a category update may change (kind and parent are fixed once created).
EDITABLE_FIELDS = frozenset({"name", "icon", "color", "is_archived", "sort_order"})


def update_category(
    db: Session, user_id: uuid.UUID, category_id: uuid.UUID, changes: Mapping[str, object]
) -> Category:
    """Apply the given fields only; None clears the icon or colour."""
    unknown = set(changes) - EDITABLE_FIELDS
    if unknown:  # the request schema already prevents this; never update other columns
        raise ValueError(f"not editable: {sorted(unknown)}")
    category = get_category(db, user_id, category_id)
    new_name = changes.get("name")
    if isinstance(new_name, str) and category_repository.name_taken(
        db, user_id, category.kind, new_name, exclude_id=category.id
    ):
        raise _duplicate_name(category.kind)
    for field, value in changes.items():
        setattr(category, field, value)
    _flush_or_duplicate(db, category.kind)
    db.commit()
    return category


def delete_category(db: Session, user_id: uuid.UUID, category_id: uuid.UUID) -> None:
    """Soft-delete an unused category (docs/DATABASE.md §1); its name becomes free again."""
    category = get_category(db, user_id, category_id)
    if category_repository.has_live_children(db, user_id, category.id):
        raise ConflictError(
            "This category has sub-categories. Archive it instead, or delete its "
            "sub-categories first.",
            code="category_in_use",
        )
    if category_repository.has_live_transactions(db, user_id, category.id):
        raise ConflictError(
            "This category has transactions. Archive it instead to keep them in your history.",
            code="category_in_use",
        )
    if category_repository.has_live_budgets(db, user_id, category.id):
        raise ConflictError(
            "This category has budgets. Archive it instead, or delete its budgets first.",
            code="category_in_use",
        )
    category.deleted_at = datetime.now(UTC)
    db.commit()

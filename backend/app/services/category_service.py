"""Categories (docs/DATABASE.md §4.6). T-107: the default set copied to every new user.

Each user gets their own copies (decision D-04): there are no shared rows, and users can
rename, recolour or archive the defaults like any category they create.
"""

import uuid
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.models import Category
from app.repositories import category_repository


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

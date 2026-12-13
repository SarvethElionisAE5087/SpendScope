"""The AI assistant's tools (docs/SECURITY.md §10, D-28): four read-only tools (M5B step 2,
T-515) and one that drafts a transaction (step 4, T-522, F-47).

- Bound to the signed-in user by the server: `ToolBox(db, user)`. No tool takes a user ID,
  or any ID at all, so the model has no way to ask for another user's data.
- Each tool calls the same user-scoped service as the REST API and returns only what an
  answer needs: totals, category and goal names, budgets. No tool returns single
  transactions, merchants or notes, so transaction notes never reach the model (D-28).
- `propose_transaction` writes nothing. It checks a draft the user asked for (amount, date,
  one of their category names, merchant; never a note) and the service stores it with the
  tool call. Only the user saves it, from the app (`POST /assistant/messages/{id}/confirm`).
- Arguments are validated and capped: a period is at most 366 days, from 2000 on, and a
  budget month is at most the current one. A bad call goes back to the model as an error
  it can correct; it never raises.
"""

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.integrations.llm import ToolCall, ToolResult, ToolSpec
from app.models import Category, User
from app.repositories import category_repository
from app.schemas.budgets import BudgetRead
from app.schemas.common import MAX_AMOUNT
from app.schemas.transactions import Merchant
from app.services import analytics_service, budget_service, goal_service, user_service

MAX_PERIOD_DAYS = 366
FIRST_DATE = date(2000, 1, 1)
# More than any real category list; keeps a result small.
MAX_CATEGORIES = 30
# Drafts per question: "spent 450 on groceries and 200 on fuel" is two.
MAX_DRAFTS = 3
DRAFT_TOOL = "propose_transaction"
# Shown between a main category and its sub-category, as in the app.
_ARROW = "\u203a"  # the single right-pointing angle quotation mark
CATEGORY_SEPARATOR = f" {_ARROW} "


class _Arguments(BaseModel):
    # An unexpected argument, such as a user ID, is an error, not ignored.
    model_config = ConfigDict(extra="forbid")


class PeriodArguments(_Arguments):
    start_date: date = Field(description="First day of the period, YYYY-MM-DD.")
    end_date: date = Field(description="Last day of the period, inclusive, YYYY-MM-DD.")

    @model_validator(mode="after")
    def _a_sensible_period(self) -> "PeriodArguments":
        if self.start_date < FIRST_DATE:
            raise ValueError("start_date must be 2000-01-01 or later")
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        if (self.end_date - self.start_date).days + 1 > MAX_PERIOD_DAYS:
            raise ValueError(f"a period can be at most {MAX_PERIOD_DAYS} days; ask for less")
        return self


class MonthArguments(_Arguments):
    month: str = Field(
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="The month, YYYY-MM, for example 2026-11."
    )


class NoArguments(_Arguments):
    pass


class DraftArguments(_Arguments):
    """A transaction the user asked to log. There is deliberately no note (D-28)."""

    type: Literal["expense", "income"] = Field(
        description="expense for money spent, income for money received."
    )
    amount: Annotated[str, Field(pattern=r"^\d{1,12}(\.\d{1,2})?$")] = Field(
        description='The amount as a decimal string with at most 2 decimals, e.g. "450.00".'
    )
    occurred_on: date = Field(
        description="The day it happened, YYYY-MM-DD: today, or an earlier day the user "
        "named, such as yesterday."
    )
    category: str | None = Field(
        default=None,
        max_length=130,
        description="The category the user named, e.g. Groceries, or else one of theirs that "
        "clearly fits. The server matches it to the user's categories and, if none matches, "
        "answers with their names. Leave it out only if the user named none and none clearly "
        "fits; the user picks one when saving.",
    )
    merchant: Merchant | None = Field(
        default=None, description="Who was paid, or who paid, if the user said so."
    )


class ToolRefusedError(Exception):
    """A valid call the tool still cannot answer; the message goes back to the model."""


def _money(value: Decimal) -> str:
    return f"{value:.2f}"


def _period(arguments: PeriodArguments) -> dict[str, str]:
    return {"from": arguments.start_date.isoformat(), "to": arguments.end_date.isoformat()}


def _spending_summary(db: Session, user: User, arguments: PeriodArguments) -> dict[str, Any]:
    totals = analytics_service.period_totals(db, user, arguments.start_date, arguments.end_date)
    return {
        "period": _period(arguments),
        "currency": totals.currency,
        "income": _money(totals.income_total),
        "spending": _money(totals.expense_total),
        "net": _money(totals.net),
        "savings_rate_percent": totals.savings_rate_percent,
        "transaction_count": totals.transaction_count,
    }


def _category_breakdown(db: Session, user: User, arguments: PeriodArguments) -> dict[str, Any]:
    spending = analytics_service.spending_by_category(
        db, user, arguments.start_date, arguments.end_date
    )
    return {
        "period": _period(arguments),
        "currency": spending.currency,
        "total_spending": _money(spending.total),
        "categories": [
            {"category": item.name, "amount": _money(item.amount), "percent": item.percent}
            for item in spending.items[:MAX_CATEGORIES]
        ],
    }


def _budget(budget: BudgetRead) -> dict[str, Any]:
    return {
        "category": budget.category.name if budget.category else "All spending",
        "budget": _money(budget.amount),
        "spent": _money(budget.spent),
        "remaining": _money(budget.remaining),
        "percent_used": budget.percent_used,
        "status": budget.status,
    }


def _budget_status(db: Session, user: User, arguments: MonthArguments) -> dict[str, Any]:
    month = budget_service.parse_month(arguments.month)
    # Reading a month fills in its repeating budgets, as the app does; a future month would
    # get rows that later budget changes do not reach.
    if month > budget_service.current_month(db, user):
        raise ToolRefusedError("Budgets can be checked for this month or earlier.")
    view = budget_service.list_month(db, user.id, month)
    return {
        "month": view.month,
        "currency": user_service.get_profile(db, user).base_currency,
        "overall": _budget(view.overall) if view.overall else None,
        "budgets": [_budget(item) for item in view.items],
    }


def _goal_progress(db: Session, user: User, arguments: NoArguments) -> dict[str, Any]:
    return {
        "goals": [
            {
                "name": goal.name,
                "currency": goal.currency,
                "target": _money(goal.target_amount),
                "saved": _money(goal.saved),
                "remaining": _money(goal.remaining),
                "percent": goal.percent,
                "status": goal.status,
                "target_date": goal.target_date.isoformat() if goal.target_date else None,
            }
            for goal in goal_service.list_goals(db, user.id)
        ]
    }


def _normalised(name: str) -> str:
    """Case, spacing, and ">" in place of the separator arrow do not matter: "food > snacks"
    matches the sub-category Snacks of Food."""
    parts = name.replace(">", _ARROW).split(_ARROW)
    return _ARROW.join(" ".join(part.split()) for part in parts).casefold()


def _category_labels(categories: list[Category]) -> dict[uuid.UUID, str]:
    """The main category's name, or main and sub-category joined by the arrow, as the app
    shows them."""
    by_id = {category.id: category for category in categories}
    labels = {}
    for category in categories:
        parent = by_id.get(category.parent_id) if category.parent_id else None
        labels[category.id] = (
            f"{parent.name}{CATEGORY_SEPARATOR}{category.name}" if parent else category.name
        )
    return labels


def _find_category(db: Session, user: User, kind: str, name: str) -> tuple[uuid.UUID, str]:
    """The user's live category of this kind called `name`, or by its label with the main
    category."""
    categories = category_repository.list_for_user(db, user.id, kind=kind, include_archived=False)
    labels = _category_labels(categories)
    wanted = _normalised(name)
    # Names are unique per user and kind, so at most one category matches.
    for category in categories:
        if wanted in (_normalised(category.name), _normalised(labels[category.id])):
            return category.id, labels[category.id]
    choices = sorted(labels.values())[: MAX_CATEGORIES * 2]
    raise ToolRefusedError(
        f"The user has no {kind} category with that name. Use one of: "
        + "; ".join(choices)
        + ". Or leave category out and the user picks one."
    )


@dataclass(frozen=True)
class _Output:
    # What the model is told.
    payload: dict[str, Any]
    # Kept on the server with the tool call, never sent to the model: the draft with its
    # category ID.
    draft: dict[str, Any] | None = None


def _propose_transaction(db: Session, user: User, arguments: DraftArguments) -> _Output:
    profile = user_service.get_profile(db, user)
    today = datetime.now(UTC).astimezone(ZoneInfo(profile.time_zone)).date()
    if arguments.occurred_on > today:
        raise ToolRefusedError(
            f"occurred_on must be today ({today.isoformat()}) or earlier; drafts are for money "
            "already spent or received."
        )
    if arguments.occurred_on < FIRST_DATE:
        raise ToolRefusedError("occurred_on must be 2000-01-01 or later.")
    amount = Decimal(arguments.amount)
    if not Decimal("0") < amount <= MAX_AMOUNT:
        raise ToolRefusedError("amount must be more than 0.")
    category_id, category = (
        _find_category(db, user, arguments.type, arguments.category)
        if arguments.category
        else (None, None)
    )
    shown = {
        "type": arguments.type,
        "amount": _money(amount),
        "currency": profile.base_currency,
        "occurred_on": arguments.occurred_on.isoformat(),
        "category": category,
        "merchant": arguments.merchant,
    }
    return _Output(
        payload={
            "draft": shown,
            "saved": False,
            "next_step": "The app shows the draft to the user as a card. Nothing is saved "
            "until they check it and tap Save. Tell them that.",
        },
        draft={
            "type": arguments.type,
            "amount": _money(amount),
            "currency": profile.base_currency,
            "occurred_on": arguments.occurred_on.isoformat(),
            "category_id": str(category_id) if category_id else None,
            "merchant": arguments.merchant,
        },
    )


_Run = Callable[[Session, User, Any], dict[str, Any] | _Output]


@dataclass(frozen=True)
class _Tool:
    spec: ToolSpec
    arguments: type[_Arguments]
    run: _Run


def _tool(
    name: str,
    description: str,
    arguments: type[_Arguments],
    run: _Run,
) -> _Tool:
    return _Tool(ToolSpec(name, description, arguments.model_json_schema()), arguments, run)


TOOLS: dict[str, _Tool] = {
    tool.spec.name: tool
    for tool in (
        _tool(
            "get_spending_summary",
            "Total income, total spending, net (income minus spending), savings rate and the "
            "number of transactions in a period of up to 366 days.",
            PeriodArguments,
            _spending_summary,
        ),
        _tool(
            "get_category_breakdown",
            "Spending per category in a period of up to 366 days, largest first, with each "
            "category's share of the total. Sub-categories count in their main category.",
            PeriodArguments,
            _category_breakdown,
        ),
        _tool(
            "get_budget_status",
            "The budgets of one month, this month or earlier: for each category budget and "
            "the overall budget, the amount, what was spent, what remains, the percentage "
            "used and the status (ok, warning or exceeded).",
            MonthArguments,
            _budget_status,
        ),
        _tool(
            "get_goal_progress",
            "The savings goals: target, amount saved, what remains, percentage reached, "
            "status and target date.",
            NoArguments,
            _goal_progress,
        ),
        _tool(
            DRAFT_TOOL,
            "Draft an expense or income the user asked you to log, for them to check and "
            "save in the app. It saves nothing. Use it only when the user asks to add or log "
            f"a transaction; at most {MAX_DRAFTS} per message. Take the amount and date from "
            "what the user wrote; if the amount is missing or unclear, ask instead.",
            DraftArguments,
            _propose_transaction,
        ),
    )
}
SPECS: tuple[ToolSpec, ...] = tuple(tool.spec for tool in TOOLS.values())


@dataclass(frozen=True)
class ToolOutcome:
    result: ToolResult
    name: str
    # The validated arguments; None when the call was rejected.
    arguments: dict[str, Any] | None
    # What the tool returned, or the error message.
    payload: dict[str, Any]
    # A transaction draft to store with the call (propose_transaction only).
    draft: dict[str, Any] | None = None


def _validation_messages(error: ValidationError) -> str:
    """Field and message only: never the values the model sent."""
    parts = []
    for item in error.errors(include_input=False, include_url=False):
        field = ".".join(str(part) for part in item["loc"])
        message = str(item["msg"]).removeprefix("Value error, ")
        parts.append(f"{field}: {message}" if field else message)
    return "; ".join(parts)


class ToolBox:
    """The tools of one signed-in user. The model chooses tools and arguments; the user
    comes from the access token and cannot be changed by the model."""

    def __init__(self, db: Session, user: User) -> None:
        self._db = db
        self._user = user
        # One ToolBox serves one question.
        self._drafts = 0

    def run(self, call: ToolCall) -> ToolOutcome:
        tool = TOOLS.get(call.name)
        if tool is None:
            return rejected(call, "There is no tool with this name.")
        if call.name == DRAFT_TOOL and self._drafts >= MAX_DRAFTS:
            return rejected(call, f"At most {MAX_DRAFTS} drafts per message.")
        try:
            arguments = tool.arguments.model_validate(call.arguments)
        except ValidationError as exc:
            return rejected(call, _validation_messages(exc))
        validated = arguments.model_dump(mode="json")
        try:
            output = tool.run(self._db, self._user, arguments)
        except ToolRefusedError as exc:
            return rejected(call, str(exc), validated)
        except AppError as exc:
            return rejected(call, exc.detail, validated)
        if not isinstance(output, _Output):
            output = _Output(output)
        if output.draft is not None:
            self._drafts += 1
        content = json.dumps(output.payload, ensure_ascii=False)
        return ToolOutcome(
            ToolResult(call.id, content), call.name, validated, output.payload, output.draft
        )


def rejected(call: ToolCall, message: str, arguments: dict[str, Any] | None = None) -> ToolOutcome:
    """A call that produced no result: the message goes back to the model as an error."""
    payload = {"error": message}
    result = ToolResult(call.id, json.dumps(payload, ensure_ascii=False), is_error=True)
    return ToolOutcome(result, call.name, arguments, payload)

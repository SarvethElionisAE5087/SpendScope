"""The AI assistant's read-only tools (M5B step 2, T-515; docs/SECURITY.md §10, D-28).

- Bound to the signed-in user by the server: `ToolBox(db, user)`. No tool takes a user ID,
  or any ID at all, so the model has no way to ask for another user's data.
- Each tool calls the same user-scoped service as the REST API and returns only what an
  answer needs: totals, category and goal names, budgets. No tool returns single
  transactions, merchants or notes, so transaction notes never reach the model (D-28).
- Arguments are validated and capped: a period is at most 366 days, from 2000 on, and a
  budget month is at most the current one. A bad call goes back to the model as an error
  it can correct; it never raises.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.integrations.llm import ToolCall, ToolResult, ToolSpec
from app.models import User
from app.schemas.budgets import BudgetRead
from app.services import analytics_service, budget_service, goal_service, user_service

MAX_PERIOD_DAYS = 366
FIRST_DATE = date(2000, 1, 1)
# More than any real category list; keeps a result small.
MAX_CATEGORIES = 30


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


@dataclass(frozen=True)
class _Tool:
    spec: ToolSpec
    arguments: type[_Arguments]
    run: Callable[[Session, User, Any], dict[str, Any]]


def _tool(
    name: str,
    description: str,
    arguments: type[_Arguments],
    run: Callable[[Session, User, Any], dict[str, Any]],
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

    def run(self, call: ToolCall) -> ToolOutcome:
        tool = TOOLS.get(call.name)
        if tool is None:
            return rejected(call, "There is no tool with this name.")
        try:
            arguments = tool.arguments.model_validate(call.arguments)
        except ValidationError as exc:
            return rejected(call, _validation_messages(exc))
        validated = arguments.model_dump(mode="json")
        try:
            payload = tool.run(self._db, self._user, arguments)
        except ToolRefusedError as exc:
            return rejected(call, str(exc), validated)
        except AppError as exc:
            return rejected(call, exc.detail, validated)
        content = json.dumps(payload, ensure_ascii=False)
        return ToolOutcome(ToolResult(call.id, content), call.name, validated, payload)


def rejected(call: ToolCall, message: str, arguments: dict[str, Any] | None = None) -> ToolOutcome:
    """A call that produced no result: the message goes back to the model as an error."""
    payload = {"error": message}
    result = ToolResult(call.id, json.dumps(payload, ensure_ascii=False), is_error=True)
    return ToolOutcome(result, call.name, arguments, payload)

"""Notification settings, one row per user (docs/DATABASE.md §4.13).

Stored from the MVP and used once notifications arrive in Phase 2. Report and marketing
emails are opt-in (off by default). Security emails (verification, password reset,
new-device sign-in) are always sent and have no setting here.
"""

import uuid
from datetime import time

from sqlalchemy import ForeignKey, false, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class NotificationPreferences(TimestampMixin, Base):
    __tablename__ = "notification_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    # Master switch for all non-security email.
    email_enabled: Mapped[bool] = mapped_column(server_default=true())
    in_app_enabled: Mapped[bool] = mapped_column(server_default=true())
    budget_alerts: Mapped[bool] = mapped_column(server_default=true())
    recurring_reminders: Mapped[bool] = mapped_column(server_default=true())
    goal_milestones: Mapped[bool] = mapped_column(server_default=true())
    monthly_report_email: Mapped[bool] = mapped_column(server_default=false())
    weekly_summary_email: Mapped[bool] = mapped_column(server_default=false())
    product_updates: Mapped[bool] = mapped_column(server_default=false())
    # Local times in the user's time zone; no notifications in between.
    quiet_hours_start: Mapped[time | None]
    quiet_hours_end: Mapped[time | None]

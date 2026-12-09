"""Daily job: erase what users deleted, once its 30 days are over (T-402, T-409).

    python -m app.jobs.purge          (locally, from backend/)
    python app/jobs/purge.py          (in the container image, which sets PYTHONPATH)

- Accounts whose deletion grace period has ended, with everything they own.
- Items deleted in the app (transactions, budgets, goals, contributions, categories,
  income sources) more than 30 days ago.
- AI conversations idle for 180 days, and AI usage records older than 30 days.

In production it runs nightly as the Container Apps job `spendscope-purge` (T-404,
docs/DEPLOYMENT.md).
"""

import sys

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import configure_logging
from app.services.account_service import purge_deleted_accounts
from app.services.assistant_service import purge_expired
from app.services.retention_service import purge_deleted_items


def main() -> None:
    # The same JSON logs as the API, so each "Account purged" record (account ID only) reaches
    # the hosted log store. Without this, Python drops INFO records.
    configure_logging(get_settings().log_level)
    with get_session_factory()() as db:
        accounts = purge_deleted_accounts(db)
        items = purge_deleted_items(db)
        assistant = purge_expired(db)
    sys.stdout.write(
        f"Purged {accounts} account(s), {sum(items.values())} deleted item(s) and "
        f"{sum(assistant.values())} expired AI record(s)." + chr(10)
    )


if __name__ == "__main__":
    main()

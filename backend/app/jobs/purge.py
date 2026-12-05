"""Daily job: erase what users deleted, once its 30 days are over (T-402, T-409).

    python -m app.jobs.purge

- Accounts whose deletion grace period has ended, with everything they own.
- Items deleted in the app (transactions, budgets, goals, contributions, categories,
  income sources) more than 30 days ago.

Scheduling it (cron, a hosted scheduler) is part of the hosting setup (T-404).
"""

import sys

from app.core.database import get_session_factory
from app.services.account_service import purge_deleted_accounts
from app.services.retention_service import purge_deleted_items


def main() -> None:
    with get_session_factory()() as db:
        accounts = purge_deleted_accounts(db)
        items = purge_deleted_items(db)
    sys.stdout.write(
        f"Purged {accounts} account(s) and {sum(items.values())} deleted item(s)." + chr(10)
    )


if __name__ == "__main__":
    main()

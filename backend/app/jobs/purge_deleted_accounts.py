"""Daily job (T-402): purge accounts whose 30-day deletion grace period has ended.

    python -m app.jobs.purge_deleted_accounts

Scheduling it (cron, a hosted scheduler) is part of the hosting setup (T-404).
"""

import sys

from app.core.database import get_session_factory
from app.services.account_service import purge_deleted_accounts


def main() -> None:
    with get_session_factory()() as db:
        count = purge_deleted_accounts(db)
    sys.stdout.write(f"Purged {count} account(s)." + chr(10))


if __name__ == "__main__":
    main()

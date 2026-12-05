"""The signed-in user's account and profile (T-106, docs/API_DOCUMENTATION.md §3.4, §3.5).

Every route acts on the authenticated user only; there is no user ID in the path.
"""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.core.errors import ValidationFailedError
from app.core.rate_limit import auth_rate_limits
from app.schemas.account import DeleteAccountRequest, DeletionScheduled
from app.schemas.auth import AcceptTermsRequest
from app.schemas.users import MeRead, MeUpdate, ProfileRead, ProfileUpdate
from app.services import (
    account_service,
    auth_service,
    consent_service,
    export_service,
    user_service,
)

# Authentication at router level protects any route added here later, even one that does
# not ask for the user (docs/SECURITY.md §3.5). FastAPI runs it once per request.
router = APIRouter(
    prefix="/users/me",
    tags=["users"],
    dependencies=[Depends(get_current_user), Depends(no_store)],
)


def _me(db: DbSession, user: CurrentUser) -> MeRead:
    return MeRead.from_user_and_profile(user, user_service.get_profile(db, user))


@router.get("")
def get_me(user: CurrentUser, db: DbSession) -> MeRead:
    """Account, profile and onboarding state."""
    return _me(db, user)


@router.patch("")
def update_me(body: MeUpdate, user: CurrentUser, db: DbSession) -> MeRead:
    """Change the display name."""
    user_service.update_display_name(db, user, body.display_name)
    return _me(db, user)


@router.get("/profile")
def get_profile(user: CurrentUser, db: DbSession) -> ProfileRead:
    return ProfileRead.from_profile(user_service.get_profile(db, user))


@router.patch("/profile")
def update_profile(body: ProfileUpdate, user: CurrentUser, db: DbSession) -> ProfileRead:
    """Change only the fields sent; `null` clears an optional field."""
    profile = user_service.update_profile(db, user, body.model_dump(exclude_unset=True))
    return ProfileRead.from_profile(profile)


@router.post("/onboarding/complete")
def complete_onboarding(user: CurrentUser, db: DbSession) -> MeRead:
    """Mark onboarding as finished (idempotent). The app then shows the dashboard."""
    user_service.complete_onboarding(db, user)
    return _me(db, user)


@router.post("/export")
def export_my_data(user: CurrentUser, db: DbSession) -> JSONResponse:
    """Download everything SpendScope holds about you as one JSON file (T-402)."""
    filename, document = export_service.full_export(db, user)
    return JSONResponse(
        document,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


@router.delete("", status_code=status.HTTP_202_ACCEPTED)
def delete_my_account(
    body: DeleteAccountRequest, user: CurrentUser, db: DbSession
) -> DeletionScheduled:
    """Delete the account (T-402). Every session ends now; the data is purged after 30 days.

    Signing in again before then cancels the deletion. Wrong passwords are limited per
    account, as for a password change.
    """
    throttle_key = str(user.id)
    auth_rate_limits.account_deletion_failures.check(throttle_key)
    try:
        purge_after = account_service.request_deletion(db, user, body.password)
    except ValidationFailedError as exc:
        if exc.code == auth_service.WRONG_PASSWORD_CODE:
            auth_rate_limits.account_deletion_failures.record_failure(throttle_key)
        raise
    auth_rate_limits.account_deletion_failures.record_success(throttle_key)
    return DeletionScheduled(
        purge_after=purge_after,
        detail="You have been signed out everywhere. Sign in again before the purge date to "
        "cancel the deletion.",
    )


@router.post("/terms")
def accept_terms(body: AcceptTermsRequest, user: CurrentUser, db: DbSession) -> MeRead:
    """Accept the current terms and privacy notice, confirming you are 18 or older."""
    consent_service.accept_terms(db, user, body.version)
    return _me(db, user)

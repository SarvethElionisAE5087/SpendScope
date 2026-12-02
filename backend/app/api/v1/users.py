"""The signed-in user's account and profile (T-106, docs/API_DOCUMENTATION.md §3.4, §3.5).

Every route acts on the authenticated user only; there is no user ID in the path.
"""

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, DbSession, get_current_user, no_store
from app.schemas.users import MeRead, MeUpdate, ProfileRead, ProfileUpdate
from app.services import user_service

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

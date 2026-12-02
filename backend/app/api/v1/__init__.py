"""Version 1 of the SpendScope API. Feature routers are included here."""

from fastapi import APIRouter

from app.api.v1 import auth, health, users

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)

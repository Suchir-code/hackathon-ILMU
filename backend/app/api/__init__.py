from fastapi import APIRouter

from app.api import health, mock, rights

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(rights.router)
api_router.include_router(mock.router)

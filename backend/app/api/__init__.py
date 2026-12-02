from fastapi import APIRouter

from app.api import (
    agreements,
    changes,
    confirmations,
    health,
    jobs,
    mock,
    payments,
    profile,
    rights,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(rights.router)
api_router.include_router(jobs.router)
api_router.include_router(agreements.router)
api_router.include_router(changes.router)
api_router.include_router(confirmations.router)
api_router.include_router(payments.router)
api_router.include_router(profile.router)
api_router.include_router(webhooks.router)
api_router.include_router(mock.router)

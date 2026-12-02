import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.core.config import get_settings
from app.core.errors import configure_logging, install_error_handlers

settings = get_settings()
configure_logging(logging.INFO)
logger = logging.getLogger("dahjanji.main")

app = FastAPI(title="Dah Janji API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_error_handlers(app)

app.include_router(api_router, prefix="/api/v1")

logger.info("startup complete")

"""FastAPI app entry point.

The repo root (parent of backend/) is prepended to sys.path before the routers
import, so integrations/ (and ai_engine/ later) import regardless of the
directory uvicorn was launched from.
"""

import logging
import sys
from pathlib import Path

# Repo root = parent of backend/.
REPO_ROOT = str(Path(__file__).resolve().parents[2])
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from fastapi import FastAPI  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from app.api import api_router  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.errors import configure_logging, install_error_handlers  # noqa: E402

settings = get_settings()
configure_logging(logging.INFO)
logger = logging.getLogger("dahjanji.main")


def _module_available(name: str) -> bool:
    import importlib.util

    return importlib.util.find_spec(name) is not None


app = FastAPI(title="Dah Janji API", version="0.2.0")


def _warm_up_job_tagger() -> None:
    """Train our job-detail tagger (about 2 s) in the background at startup."""
    import threading

    from app.services import job_tagger

    threading.Thread(target=job_tagger.model, name="job-tagger-warmup", daemon=True).start()


_warm_up_job_tagger()

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_error_handlers(app)

app.include_router(api_router, prefix="/api/v1")

logger.info(
    "startup complete integrations=%s ai_engine=%s",
    _module_available("integrations"),
    _module_available("ai_engine"),
)

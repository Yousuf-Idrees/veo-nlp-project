"""VEO backend entry point: `uvicorn app.main:app --reload` (run from backend/)."""

import logging

from fastapi import FastAPI

from app.api.v1 import VERSION, router
from app.core.errors import register_error_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(title="VEO backend", version=VERSION)
register_error_handlers(app)
app.include_router(router)

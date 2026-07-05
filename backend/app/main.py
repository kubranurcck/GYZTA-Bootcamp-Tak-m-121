import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import (
    SupplierIQError,
    database_error_handler,
    http_error_handler,
    supplieriq_error_handler,
    unexpected_error_handler,
)

logging.basicConfig(level=logging.INFO)

settings = get_settings()
app = FastAPI(title=settings.app_name)
app.add_exception_handler(SupplierIQError, supplieriq_error_handler)
app.add_exception_handler(HTTPException, http_error_handler)
app.add_exception_handler(SQLAlchemyError, database_error_handler)
app.add_exception_handler(Exception, unexpected_error_handler)
app.include_router(api_router, prefix="/api/v1")


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

frontend_dir = settings.frontend_directory
if frontend_dir.exists():
    static_dir = frontend_dir / "js"
    if static_dir.exists():
        app.mount("/js", StaticFiles(directory=static_dir), name="frontend-js")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    index_path = Path(settings.frontend_directory) / "index.html"
    return FileResponse(index_path)

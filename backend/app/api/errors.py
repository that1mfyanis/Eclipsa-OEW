"""Uniform error envelope: {code, message, details, revision}."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None, revision: Optional[str] = None):
        self.status, self.code, self.message, self.details, self.revision = status, code, message, details, revision


def install(app):
    @app.exception_handler(ApiError)
    async def _api_error(_: Request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content={
            "code": exc.code, "message": exc.message, "details": exc.details, "revision": exc.revision})

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={
            "code": "REQUEST_VALIDATION_FAILED", "message": "request body failed validation",
            "details": exc.errors(), "revision": None}, )

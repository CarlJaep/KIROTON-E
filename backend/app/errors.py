"""Uniform error body: {"code": "...", "message": "..."} (design.md > Backend API)."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("fitmirror")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


# Codes raised by modules that are the caller's fault (4xx). Everything else -> 502.
CLIENT_ERROR_STATUS = {
    "height_out_of_range": 422,
    "no_person": 422,
    "multiple_persons": 422,
    "unsupported_category": 422,
    "size_out_of_range": 422,
    "insufficient_input": 400,
    "invalid_image": 400,  # raised by the 3D body adapter
}


def from_module_exception(e: Exception) -> ApiError:
    """Maps BodyError / GarmentError / ModuleError (anything with .code, .message)."""
    code = getattr(e, "code", None)
    if code in CLIENT_ERROR_STATUS:
        return ApiError(CLIENT_ERROR_STATUS[code], code, str(getattr(e, "message", "") or "Invalid input."))
    # Only the exception type is logged: no photo data or measurements.
    log.error("module failed: %s", type(e).__name__)
    return ApiError(502, "module_error", "처리 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.")


def _body(code: str, message: str) -> dict:
    return {"code": code, "message": message}


def register(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, e: ApiError):
        return JSONResponse(_body(e.code, e.message), status_code=e.status)

    @app.exception_handler(RequestValidationError)
    async def _val(_: Request, e: RequestValidationError):
        fields = ", ".join(".".join(str(p) for p in err["loc"][1:]) or str(err["loc"][0]) for err in e.errors())
        return JSONResponse(_body("invalid_request", f"입력값이 올바르지 않습니다: {fields}"), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, e: StarletteHTTPException):
        code = "not_found" if e.status_code == 404 else f"http_{e.status_code}"
        return JSONResponse(_body(code, str(e.detail)), status_code=e.status_code)

    @app.exception_handler(Exception)
    async def _any(_: Request, e: Exception):
        log.error("unhandled: %s", type(e).__name__)
        return JSONResponse(_body("internal_error", "서버 오류가 발생했습니다."), status_code=500)

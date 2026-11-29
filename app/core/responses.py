from __future__ import annotations

from typing import Any, Literal

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorResponse(BaseModel):
    status: Literal["error"] = "error"
    code: int
    message: str
    details: list[dict[str, Any]] | None = None


class MessageResponse(BaseModel):
    status: Literal["success"] = "success"
    message: str


class StringListResponse(BaseModel):
    status: Literal["success"] = "success"
    data: list[str]


class CountByTypeResponse(BaseModel):
    status: Literal["success"] = "success"
    data: dict[str, int]


def success_response(
    data: Any | None = None,
    message: str = "success",
    status_code: int = 200,
    **kwargs: Any,
) -> JSONResponse:
    content: dict[str, Any] = {"status": "success"}
    if data is not None:
        content["data"] = data
    if message != "success":
        content["message"] = message

    content.update(kwargs)
    return JSONResponse(content=jsonable_encoder(content), status_code=status_code)


def error_response(
    message: str,
    code: int = 400,
    *,
    details: Any | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    content: dict[str, Any] = {
        "status": "error",
        "code": code,
        "message": message,
    }
    if details is not None:
        content["details"] = details
    return JSONResponse(
        content=jsonable_encoder(content),
        status_code=code,
        headers=headers,
    )

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """Standard API response envelope."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    success: bool
    code: str
    message: str
    data: T | None = None
    trace_id: str | None = None

    @classmethod
    def success_response(
        cls,
        data: T | None = None,
        message: str = "OK",
        code: str = "OK",
        trace_id: str | None = None,
    ) -> "ApiResponse[T]":
        """Build a successful response envelope."""

        return cls(
            success=True,
            code=code,
            message=message,
            data=data,
            trace_id=trace_id,
        )

    @classmethod
    def error_response(
        cls,
        code: str,
        message: str,
        trace_id: str | None = None,
        data: Any | None = None,
    ) -> "ApiResponse[Any]":
        """Build a failed response envelope."""

        return cls(
            success=False,
            code=code,
            message=message,
            data=data,
            trace_id=trace_id,
        )

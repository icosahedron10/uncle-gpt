import math
from typing import Any


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details


def http_error(status: int, code: str, message: str, details: Any | None = None) -> ApiError:
    return ApiError(status, code, message, details)


def require_object(value: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise http_error(400, "INVALID_REQUEST", f"{field_name} must be an object.")
    return value


def require_string(value: Any, field_name: str, options: dict[str, Any] | None = None) -> str:
    options = options or {}
    if not isinstance(value, str) or len(value.strip()) == 0:
        raise http_error(400, "INVALID_REQUEST", f"{field_name} is required.")

    trimmed = value.strip()
    max_length = options.get("maxLength")
    if max_length and len(trimmed) > max_length:
        raise http_error(
            400,
            "INVALID_REQUEST",
            f"{field_name} must be {max_length} characters or fewer.",
        )

    return trimmed


def require_number(value: Any, field_name: str, options: dict[str, Any] | None = None) -> int | float:
    options = options or {}
    if isinstance(value, bool) or not isinstance(value, (int, float)) or math.isnan(value):
        raise http_error(400, "INVALID_REQUEST", f"{field_name} must be a number.")

    minimum = options.get("min")
    if isinstance(minimum, (int, float)) and value < minimum:
        raise http_error(400, "INVALID_REQUEST", f"{field_name} must be at least {minimum}.")

    maximum = options.get("max")
    if isinstance(maximum, (int, float)) and value > maximum:
        raise http_error(400, "INVALID_REQUEST", f"{field_name} must be at most {maximum}.")

    return value


def require_enum(value: Any, field_name: str, allowed_values: list[str]) -> str:
    if value not in allowed_values:
        allowed = ", ".join(allowed_values)
        raise http_error(400, "INVALID_REQUEST", f"{field_name} must be one of: {allowed}.")
    return value

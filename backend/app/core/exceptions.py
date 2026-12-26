from __future__ import annotations

from typing import Any, Optional


class TwiggyError(Exception):
    """Base application exception with HTTP status code and machine-readable code."""

    status_code: int = 400
    error_code: str = "BAD_REQUEST"

    def __init__(
        self,
        message: str,
        *,
        error_code: Optional[str] = None,
        status_code: Optional[int] = None,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        if status_code is not None:
            self.status_code = status_code
        self.details = details or {}

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": self.error_code,
            "message": self.message,
        }
        if self.details:
            payload["details"] = self.details
        return payload


class AuthenticationError(TwiggyError):
    status_code = 401
    error_code = "UNAUTHORIZED"


class ForbiddenError(TwiggyError):
    status_code = 403
    error_code = "FORBIDDEN"


class NotFoundError(TwiggyError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(TwiggyError):
    status_code = 409
    error_code = "CONFLICT"


class SafetyViolationError(TwiggyError):
    status_code = 422
    error_code = "SAFETY_VIOLATION"


class DietViolationError(SafetyViolationError):
    error_code = "DIET_VIOLATION"


class AllergenViolationError(SafetyViolationError):
    error_code = "ALLERGEN_VIOLATION"


class BudgetViolationError(SafetyViolationError):
    error_code = "BUDGET_VIOLATION"


class HighValueConfirmationRequiredError(TwiggyError):
    status_code = 409
    error_code = "HIGH_VALUE_CONFIRMATION_REQUIRED"


class RestaurantClosedError(TwiggyError):
    status_code = 409
    error_code = "RESTAURANT_CLOSED"


class ConfirmationError(TwiggyError):
    status_code = 409
    error_code = "INVALID_CONFIRMATION"


class ValidationError(TwiggyError):
    status_code = 422
    error_code = "VALIDATION_ERROR"

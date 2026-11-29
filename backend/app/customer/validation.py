"""Customer order input rules: the one place that decides what a valid order or payment is.

Every invalid input on the customer order routes (POST /orders, POST /orders/{token}/pay) gets
VALIDATION_STATUS and the body {"detail": "<where>: <reason>"}, the same shape as every other
error in this API. Nothing is stored when input is rejected: the body is checked before the
handler runs, and the variant check in orders.py runs before any INSERT.

New order (POST /orders):
- customer_name: a string, trimmed; 1-20 characters after trimming (so "   " is refused).
- items: a list with at least 1 drink.
- items[i].variant_id: a whole number (JSON integer; "7", 7.0 and true are refused). It must
  also exist and be available; that database check stays in orders.py and uses
  UNAVAILABLE_VARIANT.
- items[i].quantity: a whole number from 1 to 10 ("2", 1.0, true and null are refused).
- items[i].sweetness_percent: 0, 25, 50 or 100 as a JSON integer; 100 when missing.
- Any other fields (such as prices sent by the client) are ignored: prices come from the server.

Payment (POST /orders/{token}/pay):
- result: exactly "success" or "failure".

Sold-out switch (PATCH /staff/menu/{drink_id}, PLAN step 18):
- available: exactly true or false (1, 0, "true", "false" and null are refused).

Only routes on a router created with route_class=ValidationRoute use this status and shape: the
customer order router and the staff menu router. Staff login, queue, history and status
endpoints keep FastAPI's default behaviour.
"""
from typing import Annotated, Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, BeforeValidator
from pydantic_core import PydanticCustomError

# The one status code for invalid customer order input. Change this line to switch to 422.
VALIDATION_STATUS = 400

NAME_MIN, NAME_MAX = 1, 20
QUANTITY_MIN, QUANTITY_MAX = 1, 10
SWEETNESS_LEVELS = (0, 25, 50, 100)
PAYMENT_RESULTS = ("success", "failure")

NAME_REASON = f"must be {NAME_MIN}-{NAME_MAX} characters (not only spaces)"
ITEMS_REASON = "must be a list with at least 1 drink"
VARIANT_REASON = "must be a whole number (a menu option id)"
QUANTITY_REASON = f"must be a whole number from {QUANTITY_MIN} to {QUANTITY_MAX}"
SWEETNESS_REASON = "must be 0, 25, 50 or 100"
RESULT_REASON = 'must be "success" or "failure"'
REQUIRED_REASON = "is required"
OBJECT_REASON = "must be a JSON object"
BODY_REASON = "request body must be a JSON object"
UNAVAILABLE_VARIANT = "Unknown or unavailable menu variant"
AVAILABLE_REASON = "must be true or false"

_RULE = "order_rule"  # error type of our own rule failures


def _fail(reason: str):
    raise PydanticCustomError(_RULE, reason)


def _is_int(value: Any) -> bool:
    # type() rather than isinstance(): bool is a subclass of int, and true must not count as 1.
    return type(value) is int


def _check_name(value: Any) -> str:
    if not isinstance(value, str):
        _fail(NAME_REASON)
    value = value.strip()
    if not NAME_MIN <= len(value) <= NAME_MAX:
        _fail(NAME_REASON)
    return value


def _check_items(value: Any) -> Any:
    if not isinstance(value, list) or len(value) < 1:
        _fail(ITEMS_REASON)
    return value


def _check_variant(value: Any) -> int:
    if not _is_int(value):
        _fail(VARIANT_REASON)
    return value


def _check_quantity(value: Any) -> int:
    if not _is_int(value) or not QUANTITY_MIN <= value <= QUANTITY_MAX:
        _fail(QUANTITY_REASON)
    return value


def _check_sweetness(value: Any) -> int:
    if not _is_int(value) or value not in SWEETNESS_LEVELS:
        _fail(SWEETNESS_REASON)
    return value


def _check_result(value: Any) -> str:
    if not isinstance(value, str) or value not in PAYMENT_RESULTS:
        _fail(RESULT_REASON)
    return value


class OrderItemIn(BaseModel):
    variant_id: Annotated[int, BeforeValidator(_check_variant)]
    quantity: Annotated[int, BeforeValidator(_check_quantity)]
    sweetness_percent: Annotated[int, BeforeValidator(_check_sweetness)] = 100


class OrderIn(BaseModel):
    customer_name: Annotated[str, BeforeValidator(_check_name)]
    items: Annotated[list[OrderItemIn], BeforeValidator(_check_items)]


class PaymentIn(BaseModel):
    result: Annotated[str, BeforeValidator(_check_result)]


def _check_available(value: Any) -> bool:
    # type() rather than isinstance(): only JSON true / false, never 1 or "true".
    if type(value) is not bool:
        _fail(AVAILABLE_REASON)
    return value


class AvailabilityIn(BaseModel):
    available: Annotated[bool, BeforeValidator(_check_available)]


def _where(loc: tuple) -> str:
    """('body', 'items', 0, 'quantity') -> 'items[0].quantity'."""
    text = ""
    for part in loc[1:] if loc and loc[0] == "body" else loc:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += f".{part}" if text else str(part)
    return text


def reason_for(errors: list[dict]) -> str:
    """One human-readable reason for the first problem in a request body."""
    error = errors[0]
    loc = tuple(error.get("loc", ()))
    kind = error.get("type")
    if kind == "json_invalid" or loc in ((), ("body",)):
        return BODY_REASON
    where = _where(loc)
    if kind == _RULE:
        reason = error["msg"]
    elif kind == "missing":
        reason = REQUIRED_REASON
    elif kind in ("model_type", "model_attributes_type", "dict_type"):
        reason = OBJECT_REASON
    else:
        reason = error.get("msg", "is not valid")
    return f"{where}: {reason}"


class ValidationRoute(APIRoute):
    """Route class for the customer order and staff menu routers: invalid request input ->
    VALIDATION_STATUS with {"detail": reason}, instead of FastAPI's default 422 with a list of
    errors."""

    def get_route_handler(self):
        handler = super().get_route_handler()

        async def checked_handler(request: Request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                return JSONResponse(
                    status_code=VALIDATION_STATUS, content={"detail": reason_for(exc.errors())}
                )

        return checked_handler

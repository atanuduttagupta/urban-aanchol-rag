
from backend.app.orders.exceptions import (
    InvalidOrderStatusTransitionError,
)
from backend.app.orders.models import OrderStatus

ALLOWED_ORDER_STATUS_TRANSITIONS = {
    OrderStatus.DRAFT: frozenset({
        OrderStatus.PLACED,
        OrderStatus.CANCELLED,
    }),
    OrderStatus.PLACED: frozenset({
        OrderStatus.CONFIRMED,
        OrderStatus.CANCELLED,
    }),
    OrderStatus.CONFIRMED: frozenset({
        OrderStatus.PROCESSING,
        OrderStatus.CANCELLED,
    }),
    OrderStatus.PROCESSING: frozenset({
        OrderStatus.COMPLETED,
        OrderStatus.CANCELLED,
    }),
    OrderStatus.COMPLETED: frozenset(),
    OrderStatus.CANCELLED: frozenset(),
}


def validate_order_status_transition(
    current_status: OrderStatus,
    new_status: OrderStatus,
) -> None:
    """Validate whether an order status transition is permitted."""

    allowed_statuses = ALLOWED_ORDER_STATUS_TRANSITIONS[current_status]

    if new_status not in allowed_statuses:
        raise InvalidOrderStatusTransitionError(
            "Order status transition from "
            f"'{current_status.value}' to '{new_status.value}' "
            "is not permitted."
        )

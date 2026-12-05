
import pytest

from backend.app.orders.exceptions import (
    InvalidOrderStatusTransitionError,
)
from backend.app.orders.lifecycle import (
    validate_order_status_transition,
)
from backend.app.orders.models import OrderStatus


@pytest.mark.parametrize(
    "current_status,new_status",
    [
        (OrderStatus.DRAFT, OrderStatus.PLACED),
        (OrderStatus.DRAFT, OrderStatus.CANCELLED),
        (OrderStatus.PLACED, OrderStatus.CONFIRMED),
        (OrderStatus.PLACED, OrderStatus.CANCELLED),
        (OrderStatus.CONFIRMED, OrderStatus.PROCESSING),
        (OrderStatus.CONFIRMED, OrderStatus.CANCELLED),
        (OrderStatus.PROCESSING, OrderStatus.COMPLETED),
        (OrderStatus.PROCESSING, OrderStatus.CANCELLED),
    ],
)
def test_valid_order_status_transitions(
    current_status,
    new_status,
):
    validate_order_status_transition(current_status, new_status)


@pytest.mark.parametrize(
    "current_status,new_status",
    [
        (OrderStatus.DRAFT, OrderStatus.CONFIRMED),
        (OrderStatus.DRAFT, OrderStatus.PROCESSING),
        (OrderStatus.PLACED, OrderStatus.PROCESSING),
        (OrderStatus.CONFIRMED, OrderStatus.COMPLETED),
        (OrderStatus.PROCESSING, OrderStatus.PLACED),
        (OrderStatus.COMPLETED, OrderStatus.CANCELLED),
        (OrderStatus.CANCELLED, OrderStatus.PLACED),
        (OrderStatus.CANCELLED, OrderStatus.CONFIRMED),
    ],
)
def test_invalid_order_status_transitions(
    current_status,
    new_status,
):
    with pytest.raises(InvalidOrderStatusTransitionError):
        validate_order_status_transition(current_status, new_status)


@pytest.mark.parametrize(
    "status",
    list(OrderStatus),
)
def test_same_order_status_transition_is_rejected(status):
    with pytest.raises(InvalidOrderStatusTransitionError):
        validate_order_status_transition(status, status)

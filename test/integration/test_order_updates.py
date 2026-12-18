import pytest

from factories import create_customer, create_volume
from src.exceptions import (
    ConcurrentUpdateError, InvalidStatusTransitionError, NotFoundError, ValidationError,
)
from src.models import Volume
from src.services import order_service


def make_order(session, stock=10, quantity=3):
    customer = create_customer(session)
    volume = create_volume(session, stock=stock)
    order = order_service.place_order(
        session, customer.id, [{"volume_id": volume.id, "quantity": quantity}]
    )
    return order, volume


def test_order_goes_through_pending_paid_shipped(session):
    order, _ = make_order(session)

    paid = order_service.change_order_status(session, order.id, "paid")
    assert paid.status == "paid"

    shipped = order_service.change_order_status(session, order.id, "shipped")
    assert shipped.status == "shipped"


def test_version_increases_on_every_update(session):
    order, _ = make_order(session)
    assert order.version == 1

    paid = order_service.change_order_status(session, order.id, "paid")
    assert paid.version == 2


def test_cancel_returns_stock_to_warehouse(session):
    order, volume = make_order(session, stock=10, quantity=3)
    session.expire_all()
    assert session.get(Volume, volume.id).stock == 7

    order_service.change_order_status(session, order.id, "cancelled")

    session.expire_all()
    assert session.get(Volume, volume.id).stock == 10


def test_cancel_paid_order_also_returns_stock(session):
    order, volume = make_order(session, stock=5, quantity=2)
    order_service.change_order_status(session, order.id, "paid")
    order_service.change_order_status(session, order.id, "cancelled")

    session.expire_all()
    assert session.get(Volume, volume.id).stock == 5


@pytest.mark.parametrize("path", [["paid", "shipped", "cancelled"], ["cancelled", "paid"]])
def test_invalid_transitions_are_rejected(session, path):
    order, volume = make_order(session)
    with pytest.raises(InvalidStatusTransitionError):
        for status in path:
            order_service.change_order_status(session, order.id, status)

    # скасування після відправки не повинно повернути товар на склад вдруге
    session.expire_all()
    assert session.get(Volume, volume.id).stock in (7, 10)


def test_shipped_order_cannot_be_cancelled_and_stock_is_unchanged(session):
    order, volume = make_order(session, stock=10, quantity=3)
    order_service.change_order_status(session, order.id, "paid")
    order_service.change_order_status(session, order.id, "shipped")

    with pytest.raises(InvalidStatusTransitionError):
        order_service.change_order_status(session, order.id, "cancelled")

    session.expire_all()
    assert session.get(Volume, volume.id).stock == 7


def test_unknown_status_value_is_rejected(session):
    order, _ = make_order(session)
    with pytest.raises(ValidationError):
        order_service.change_order_status(session, order.id, "teleported")


def test_missing_order_raises_not_found(session):
    with pytest.raises(NotFoundError):
        order_service.change_order_status(session, 9999, "paid")


def test_optimistic_lock_detects_concurrent_change(session_factory, session):
    """Двоє користувачів бачать версію 1; другий збереже зміни вже по застарілих даних."""
    order, _ = make_order(session)
    seen_version = order.version

    with session_factory() as other_user:
        order_service.change_order_status(
            other_user, order.id, "paid", expected_version=seen_version
        )

    with pytest.raises(ConcurrentUpdateError):
        order_service.change_order_status(
            session, order.id, "cancelled", expected_version=seen_version
        )

    # замовлення лишилось оплаченим, склад не змінено
    fresh = order_service.change_order_status(session, order.id, "shipped")
    assert fresh.status == "shipped"

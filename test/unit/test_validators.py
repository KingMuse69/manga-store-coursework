"""Модульні тести: перевіряють логіку без бази даних."""
from decimal import Decimal

import pytest

from src.exceptions import InvalidStatusTransitionError, ValidationError
from src.services.validators import (
    calculate_total, normalize_order_items, validate_email, validate_full_name,
    validate_status_transition,
)


def test_calculate_total_sums_price_times_quantity():
    items = [{"price": 10.00, "quantity": 2}, {"price": 15.50, "quantity": 1}]
    assert calculate_total(items) == Decimal("35.50")


def test_calculate_total_rounds_to_cents():
    assert calculate_total([{"price": Decimal("0.333"), "quantity": 1}]) == Decimal("0.33")


def test_calculate_total_empty_is_zero():
    assert calculate_total([]) == Decimal("0.00")


def test_validate_email_normalizes_case_and_spaces():
    assert validate_email("  Test@Example.COM ") == "test@example.com"


@pytest.mark.parametrize("bad", ["", "no-at-sign", "a@b", "@example.com", "a b@c.com", None])
def test_validate_email_rejects_bad_values(bad):
    with pytest.raises(ValidationError):
        validate_email(bad)


def test_validate_full_name():
    assert validate_full_name("  Олексій ") == "Олексій"
    with pytest.raises(ValidationError):
        validate_full_name("   ")
    with pytest.raises(ValidationError):
        validate_full_name("x" * 151)


def test_normalize_order_items_ok():
    items = [{"volume_id": 1, "quantity": 2}, {"volume_id": 5, "quantity": 1}]
    assert normalize_order_items(items) == [(1, 2), (5, 1)]


@pytest.mark.parametrize(
    "items",
    [
        [],
        [{"volume_id": 1, "quantity": 0}],
        [{"volume_id": 1, "quantity": -3}],
        [{"volume_id": 1, "quantity": 1.5}],
        [{"volume_id": 1, "quantity": True}],
        [{"volume_id": "1", "quantity": 1}],
        [{"quantity": 1}],
        [{"volume_id": 1, "quantity": 1}, {"volume_id": 1, "quantity": 2}],
    ],
)
def test_normalize_order_items_rejects_bad_input(items):
    with pytest.raises(ValidationError):
        normalize_order_items(items)


@pytest.mark.parametrize(
    "current,new",
    [("pending", "paid"), ("pending", "cancelled"), ("paid", "shipped"), ("paid", "cancelled")],
)
def test_allowed_status_transitions(current, new):
    validate_status_transition(current, new)  # не має кидати помилку


@pytest.mark.parametrize(
    "current,new",
    [("pending", "shipped"), ("shipped", "cancelled"), ("cancelled", "paid"), ("paid", "pending")],
)
def test_forbidden_status_transitions(current, new):
    with pytest.raises(InvalidStatusTransitionError):
        validate_status_transition(current, new)


def test_unknown_status_is_validation_error():
    with pytest.raises(ValidationError):
        validate_status_transition("pending", "teleported")

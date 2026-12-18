import pytest
from sqlalchemy import func, select

from factories import create_customer
from src.exceptions import DuplicateEmailError, ValidationError
from src.models import Customer
from src.services import customer_service


def test_register_customer_saves_normalized_data(session):
    customer = customer_service.register_customer(session, " Anna@Example.com ", " Anna ")

    assert customer.id is not None
    assert customer.email == "anna@example.com"
    assert customer.full_name == "Anna"
    assert customer.deleted_at is None


def test_register_duplicate_email_raises_and_session_stays_usable(session):
    create_customer(session, email="dup@example.com")

    with pytest.raises(DuplicateEmailError):
        customer_service.register_customer(session, "DUP@example.com", "Other")

    # після помилки сесія працює, і в базі лише один такий покупець
    assert session.scalar(select(func.count(Customer.id))) == 1


def test_register_invalid_email_is_rejected_before_database(session):
    with pytest.raises(ValidationError):
        customer_service.register_customer(session, "not-an-email", "Anna")
    assert session.scalar(select(func.count(Customer.id))) == 0

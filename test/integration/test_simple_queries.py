from decimal import Decimal

import pytest

from factories import create_customer, create_series, create_volume
from src.repositories import catalog_repository, order_repository
from src.services import order_service


@pytest.fixture
def series_with_volumes(session):
    series = create_series(session, title="Berserk")
    volumes = [
        create_volume(session, series, number=n, price=price, stock=stock)
        for n, price, stock in [(1, "10.00", 5), (2, "20.00", 0), (3, "30.00", 2)]
    ]
    return series, volumes


def test_list_volumes_by_series_default_sorted_by_number(session, series_with_volumes):
    series, _ = series_with_volumes
    rows = catalog_repository.list_volumes_by_series(session, series.id)
    assert [r["volume_number"] for r in rows] == [1, 2, 3]
    assert rows[0]["series_title"] == "Berserk"


def test_list_volumes_filters_by_price_and_stock(session, series_with_volumes):
    series, _ = series_with_volumes
    rows = catalog_repository.list_volumes_by_series(
        session, series.id, min_price=Decimal("15"), in_stock_only=True
    )
    assert [r["volume_number"] for r in rows] == [3]


def test_list_volumes_sorted_by_price_desc_with_pagination(session, series_with_volumes):
    series, _ = series_with_volumes
    page1 = catalog_repository.list_volumes_by_series(
        session, series.id, sort="price_desc", limit=2, offset=0
    )
    page2 = catalog_repository.list_volumes_by_series(
        session, series.id, sort="price_desc", limit=2, offset=2
    )
    assert [r["price"] for r in page1] == [Decimal("30.00"), Decimal("20.00")]
    assert [r["price"] for r in page2] == [Decimal("10.00")]


def test_list_volumes_rejects_unknown_sort(session, series_with_volumes):
    series, _ = series_with_volumes
    with pytest.raises(ValueError):
        catalog_repository.list_volumes_by_series(session, series.id, sort="drop table")


def test_search_series_by_title_and_author_case_insensitive(session):
    create_series(session, title="Berserk", author_name="Kentaro Miura")
    create_series(session, title="Vagabond", author_name="Takehiko Inoue")

    by_title = catalog_repository.search_series(session, "berS")
    by_author = catalog_repository.search_series(session, "inoue")

    assert [r["title"] for r in by_title] == ["Berserk"]
    assert [r["title"] for r in by_author] == ["Vagabond"]
    assert by_author[0]["author"] == "Takehiko Inoue"


def test_search_treats_percent_as_plain_character(session):
    create_series(session, title="100% Real")
    create_series(session, title="Other")

    assert [r["title"] for r in catalog_repository.search_series(session, "%")] == ["100% Real"]


def test_search_with_sql_injection_text_is_harmless(session):
    create_series(session, title="Berserk")
    assert catalog_repository.search_series(session, "'; DROP TABLE manga_series; --") == []
    assert len(catalog_repository.search_series(session, "Berserk")) == 1


def test_list_orders_by_status_returns_customer_name(session):
    customer = create_customer(session, full_name="Ірина")
    volume = create_volume(session)
    order = order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])
    paid_order = order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])
    order_service.change_order_status(session, paid_order.id, "paid")

    rows = order_repository.list_by_status(session, "pending")

    assert [r["id"] for r in rows] == [order.id]
    assert rows[0]["customer_name"] == "Ірина"

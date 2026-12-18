from datetime import datetime, timezone
from decimal import Decimal

import pytest

from factories import create_customer, create_series, create_volume, set_order_date
from src.repositories import analytics_repository
from src.services import order_service


def buy(session, customer, items, status="paid", created_at=None):
    """Створює замовлення і переводить його в потрібний статус."""
    order = order_service.place_order(session, customer.id, items)
    if status in ("paid", "shipped"):
        order_service.change_order_status(session, order.id, "paid")
    if status == "shipped":
        order_service.change_order_status(session, order.id, "shipped")
    if status == "cancelled":
        order_service.change_order_status(session, order.id, "cancelled")
    if created_at:
        set_order_date(session, order.id, created_at)
    return order


@pytest.fixture
def shop(session):
    """Серія A (жанри Action і Fantasy): томи A1=10, A2=20. Серія B (Action): B1=5."""
    series_a = create_series(session, title="A", genres=("Action", "Fantasy"))
    series_b = create_series(session, title="B", genres=("Action",))
    a1 = create_volume(session, series_a, number=1, price="10.00", stock=100)
    a2 = create_volume(session, series_a, number=2, price="20.00", stock=100)
    b1 = create_volume(session, series_b, number=1, price="5.00", stock=100)
    return a1, a2, b1


def test_top_volumes_per_genre_ranks_by_revenue(session, shop):
    a1, a2, b1 = shop
    customer = create_customer(session)
    buy(session, customer, [{"volume_id": a1.id, "quantity": 3}, {"volume_id": a2.id, "quantity": 1}])
    buy(session, customer, [{"volume_id": b1.id, "quantity": 1}], status="shipped")

    rows = analytics_repository.top_volumes_per_genre(session, top_n=2)

    action = [r for r in rows if r["genre"] == "Action"]
    fantasy = [r for r in rows if r["genre"] == "Fantasy"]
    assert [(r["volume_id"], r["rank_in_genre"]) for r in action] == [(a1.id, 1), (a2.id, 2)]
    assert action[0]["revenue"] == Decimal("30.00")
    assert action[0]["units_sold"] == 3
    assert [r["volume_id"] for r in fantasy] == [a1.id, a2.id]

    all_action = [
        r for r in analytics_repository.top_volumes_per_genre(session, top_n=3)
        if r["genre"] == "Action"
    ]
    assert [r["volume_id"] for r in all_action] == [a1.id, a2.id, b1.id]


def test_pending_and_cancelled_orders_are_not_counted(session, shop):
    a1, _, _ = shop
    customer = create_customer(session)
    buy(session, customer, [{"volume_id": a1.id, "quantity": 1}], status="pending")
    buy(session, customer, [{"volume_id": a1.id, "quantity": 1}], status="cancelled")

    assert analytics_repository.top_volumes_per_genre(session) == []
    assert analytics_repository.monthly_revenue_by_genre(session) == []
    assert analytics_repository.customer_lifetime_value(session) == []


def test_monthly_revenue_by_genre_groups_and_applies_having(session, shop):
    a1, a2, b1 = shop
    customer = create_customer(session)
    nov = datetime(2026, 11, 15, 12, tzinfo=timezone.utc)
    dec = datetime(2026, 12, 10, 12, tzinfo=timezone.utc)
    buy(session, customer, [{"volume_id": a1.id, "quantity": 3}, {"volume_id": a2.id, "quantity": 1}], created_at=nov)
    buy(session, customer, [{"volume_id": b1.id, "quantity": 1}], status="shipped", created_at=dec)

    rows = analytics_repository.monthly_revenue_by_genre(session)
    summary = {(r["genre"], r["month"].month): (r["order_count"], r["total_revenue"]) for r in rows}
    assert summary == {
        ("Action", 11): (1, Decimal("50.00")),
        ("Fantasy", 11): (1, Decimal("50.00")),
        ("Action", 12): (1, Decimal("5.00")),
    }
    assert rows[0]["month"].month == 12  # нові місяці першими

    big_only = analytics_repository.monthly_revenue_by_genre(session, min_revenue=Decimal("10"))
    assert {(r["genre"], r["month"].month) for r in big_only} == {("Action", 11), ("Fantasy", 11)}


def test_customer_lifetime_value_tiers_and_filter(session, shop):
    a1, _, _ = shop
    vip = create_customer(session, full_name="VIP")
    regular = create_customer(session, full_name="Regular")
    newbie = create_customer(session, full_name="Newbie")
    only_pending = create_customer(session, full_name="Pending")

    item = [{"volume_id": a1.id, "quantity": 1}]  # 10.00 за замовлення
    for day in (1, 3, 5, 7, 11):
        buy(session, vip, item, created_at=datetime(2026, 11, day, 12, tzinfo=timezone.utc))
    for _ in range(3):
        buy(session, regular, item)
    buy(session, newbie, item, status="shipped")
    buy(session, only_pending, item, status="pending")

    rows = analytics_repository.customer_lifetime_value(session)

    assert [(r["full_name"], r["customer_tier"]) for r in rows] == [
        ("VIP", "VIP"), ("Regular", "Regular"), ("Newbie", "Occasional"),
    ]
    assert rows[0]["order_count"] == 5
    assert rows[0]["total_spent"] == Decimal("50.00")
    assert rows[0]["avg_order_value"] == Decimal("10.00")
    assert int(rows[0]["lifetime_days"]) == 10

    filtered = analytics_repository.customer_lifetime_value(session, min_spent=Decimal("20"))
    assert [r["full_name"] for r in filtered] == ["VIP", "Regular"]

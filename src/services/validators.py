"""Перевірка даних і прості розрахунки (без звернення до бази)."""
import re
from decimal import ROUND_HALF_UP, Decimal
from typing import Iterable

from src.exceptions import InvalidStatusTransitionError, ValidationError

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

ORDER_STATUSES = ("pending", "paid", "shipped", "cancelled")

# Які переходи статусу дозволені: з якого статусу -> у які
ALLOWED_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "pending": ("paid", "cancelled"),
    "paid": ("shipped", "cancelled"),
    "shipped": (),
    "cancelled": (),
}


def validate_email(email: str) -> str:
    """Повертає email у нижньому регістрі або кидає ValidationError."""
    if not isinstance(email, str):
        raise ValidationError("Email має бути рядком")
    cleaned = email.strip().lower()
    if len(cleaned) > 255 or not EMAIL_PATTERN.match(cleaned):
        raise ValidationError(f"Некоректний email: {email!r}")
    return cleaned


def validate_full_name(full_name: str) -> str:
    if not isinstance(full_name, str) or not full_name.strip():
        raise ValidationError("Ім'я покупця не може бути порожнім")
    cleaned = full_name.strip()
    if len(cleaned) > 150:
        raise ValidationError("Ім'я покупця задовге (максимум 150 символів)")
    return cleaned


def normalize_order_items(items: list[dict]) -> list[tuple[int, int]]:
    """Перевіряє список позицій замовлення.

    Очікує [{"volume_id": 1, "quantity": 2}, ...].
    Повертає список пар (volume_id, quantity).
    """
    if not items:
        raise ValidationError("Замовлення має містити хоча б одну позицію")

    result: list[tuple[int, int]] = []
    seen: set[int] = set()
    for item in items:
        volume_id = item.get("volume_id")
        quantity = item.get("quantity")
        # bool - це підклас int у Python, тому окремо його відсікаємо
        if not isinstance(volume_id, int) or isinstance(volume_id, bool):
            raise ValidationError(f"Некоректний volume_id: {volume_id!r}")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValidationError(f"Кількість має бути цілим числом більше 0: {quantity!r}")
        if volume_id in seen:
            raise ValidationError(f"Том {volume_id} вказано в замовленні двічі")
        seen.add(volume_id)
        result.append((volume_id, quantity))
    return result


def calculate_total(items: Iterable[dict]) -> Decimal:
    """Сума замовлення: ціна * кількість по кожній позиції, округлена до копійок.

    Очікує [{"price": 10.00, "quantity": 2}, ...].
    """
    total = sum(
        (Decimal(str(item["price"])) * item["quantity"] for item in items),
        start=Decimal("0"),
    )
    return total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validate_status_transition(current: str, new: str) -> None:
    if new not in ORDER_STATUSES:
        raise ValidationError(f"Невідомий статус замовлення: {new!r}")
    if new not in ALLOWED_TRANSITIONS[current]:
        raise InvalidStatusTransitionError(
            f"Не можна змінити статус із '{current}' на '{new}'"
        )

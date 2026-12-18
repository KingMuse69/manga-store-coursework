"""Власні помилки бізнес-логіки."""


class AppError(Exception):
    """Базова помилка додатку."""


class ValidationError(AppError):
    """Некоректні вхідні дані."""


class NotFoundError(AppError):
    """Сутність не знайдено."""


class DuplicateEmailError(AppError):
    """Покупець з таким email вже існує."""


class InsufficientStockError(AppError):
    """На складі недостатньо товару."""


class InvalidStatusTransitionError(AppError):
    """Недопустима зміна статусу замовлення."""


class ConcurrentUpdateError(AppError):
    """Дані змінив хтось інший (конфлікт оптимістичного блокування)."""


class ConflictError(AppError):
    """Операція суперечить поточному стану даних."""

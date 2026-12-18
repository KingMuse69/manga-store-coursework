"""Налаштування підключення до бази даних (береться зі змінних середовища)."""
import os


def get_database_url() -> str:
    """Повертає URL підключення до PostgreSQL.

    У Docker Compose змінну DATABASE_URL задає сервіс app.
    Для локального запуску без Docker є значення за замовчуванням.
    """
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    user = os.getenv("POSTGRES_USER", "manga_user")
    password = os.getenv("POSTGRES_PASSWORD", "manga_pass")
    db = os.getenv("POSTGRES_DB", "manga")
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = os.getenv("POSTGRES_PORT", "5433")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{db}"

"""Підключення до бази та допоміжний контекст транзакції."""
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.config import get_database_url


def create_db_engine(url: str | None = None) -> Engine:
    return create_engine(url or get_database_url(), pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    # expire_on_commit=False: після commit об'єкти лишаються доступними для читання
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def transaction(session: Session):
    """Виконує блок коду в одній транзакції.

    Якщо блок завершився без помилок, робиться COMMIT.
    Якщо виникла будь-яка помилка, робиться ROLLBACK і помилка йде далі.
    """
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise

"""Спільні налаштування тестів: окрема тестова база, очищення між тестами."""
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from src.config import get_database_url
from src.database import create_session_factory
from src.models import Base

TEST_DB_NAME = "manga_test"
MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


@pytest.fixture(scope="session")
def engine():
    """Створює чисту базу manga_test і застосовує до неї міграції."""
    base_url = make_url(get_database_url())
    admin_engine = create_engine(base_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f"DROP DATABASE IF EXISTS {TEST_DB_NAME} WITH (FORCE)"))
        conn.execute(text(f"CREATE DATABASE {TEST_DB_NAME}"))
    admin_engine.dispose()

    test_engine = create_engine(base_url.set(database=TEST_DB_NAME))
    # У міграціях лише схема (001, 002): демо-дані в тестову базу не потрапляють
    for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
        with test_engine.begin() as conn:
            conn.exec_driver_sql(sql_file.read_text(encoding="utf-8"))

    yield test_engine
    test_engine.dispose()


@pytest.fixture(scope="session")
def session_factory(engine):
    return create_session_factory(engine)


@pytest.fixture
def clean_database(engine):
    """Перед кожним тестом з базою очищаємо всі таблиці, щоб тести не впливали один на одного."""
    table_names = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {table_names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def session(session_factory, clean_database):
    with session_factory() as db_session:
        yield db_session

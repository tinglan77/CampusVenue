from collections.abc import Iterator
from pathlib import Path
import subprocess
import sys

import pytest
from sqlalchemy.orm import Session

from app.db.session import engine

BACKEND_DIR = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session", autouse=True)
def migrate_test_database() -> None:
    """Apply the formal migration to the isolated MySQL test database."""
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            "无法迁移 MySQL 测试库 campus_venue_test：\n"
            f"{result.stdout}\n{result.stderr}"
        )


@pytest.fixture
def db_session() -> Iterator[Session]:
    """Keep every test write inside an outer transaction that is rolled back."""
    with engine.connect() as connection:
        transaction = connection.begin()
        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


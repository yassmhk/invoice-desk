import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from invoice_desk.api import create_app
from invoice_desk.config import Settings

BACKEND = Path(__file__).parent.parent
SAMPLES = BACKEND / "samples" / "pdf"
API_KEY = "test-key-test-key"


@pytest.fixture(scope="session")
def database_url() -> str:
    """An empty PostgreSQL database, created by the real migrations."""
    url = os.environ.get(
        "TEST_DATABASE_URL", "postgresql+psycopg://postgres@localhost:5433/invoice_desk_test"
    )
    config = Config(BACKEND / "alembic.ini")
    config.attributes["database_url"] = url
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    return url


@pytest.fixture
def settings(database_url: str) -> Iterator[Settings]:
    yield Settings(database_url=database_url, api_key=API_KEY, _env_file=None)
    with create_engine(database_url).begin() as connection:
        connection.execute(text("TRUNCATE invoices CASCADE"))


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings), headers={"X-API-Key": API_KEY}) as client:
        yield client

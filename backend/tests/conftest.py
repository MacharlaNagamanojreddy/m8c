"""Test fixtures.

Database tests run against a real PostgreSQL database (``TEST_DATABASE_URL``, default
``agentic_automation_test``), migrated with Alembic once per session, so the schema
under test is exactly what migrations produce. Each test runs inside a transaction
that is rolled back afterwards; service-level commits become savepoints.
"""

import os
from pathlib import Path

# Pin the environment before any app module reads settings.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://abp_user:abp_password@localhost:5432/agentic_automation_test",
)
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["REDIS_URL"] = ""
# Tests must never call a real model or provider, whatever backend/.env contains.
os.environ["LLM_PROVIDER"] = "none"
os.environ["SEARCH_PROVIDER"] = "none"
os.environ["EMAIL_PROVIDER"] = "none"
os.environ["REQUIRE_EMAIL_VERIFICATION"] = "false"
os.environ["APP_BASE_URL"] = "http://testapp"

import pytest  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from alembic import command  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.rate_limit import (  # noqa: E402
    execute_limiter,
    forgot_limiter,
    link_limiter,
    login_limiter,
    mailbox_limiter,
    plan_limiter,
    register_limiter,
)
from app.db.session import get_db, get_engine  # noqa: E402
from app.main import create_app  # noqa: E402

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _ensure_database(url: str) -> None:
    target = make_url(url)
    admin = create_engine(target.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": target.database}
        )
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{target.database}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def migrated_engine():
    # This fixture drops the schema: never point it at a non-test database.
    if not (make_url(TEST_DATABASE_URL).database or "").endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must name a database ending in '_test'.")
    _ensure_database(TEST_DATABASE_URL)
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    from app.graph import setup_checkpointer

    setup_checkpointer(TEST_DATABASE_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def db(migrated_engine):
    connection = migrated_engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture(autouse=True)
def _reset_rate_limits():
    login_limiter.reset()
    register_limiter.reset()
    plan_limiter.reset()
    execute_limiter.reset()
    forgot_limiter.reset()
    mailbox_limiter.reset()
    link_limiter.reset()
    yield


@pytest.fixture
def app():
    get_settings.cache_clear()
    application = create_app()
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_client(app, db):
    """API client whose requests share the test's rolled-back transaction."""
    app.dependency_overrides[get_db] = lambda: db
    with TestClient(app) as test_client:
        yield test_client

"""Shared test fixtures: temporary SQLite DB, seeded reference data, TestClient."""

import atexit
import os
import shutil
import tempfile
from pathlib import Path

import pytest

_TMP_DIR = tempfile.mkdtemp(prefix="piksetu-tests-")
atexit.register(shutil.rmtree, _TMP_DIR, ignore_errors=True)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR) / 'piksetu-test.db'}"
os.environ["APP_ENV"] = "test"

from fastapi.testclient import TestClient  # noqa: E402

from app.db import SessionLocal, get_db, init_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed.seed import seed_all  # noqa: E402


@pytest.fixture(scope="session")
def app():
    application = create_app()

    def _override_get_db():
        with SessionLocal() as session:
            yield session

    application.dependency_overrides[get_db] = _override_get_db
    return application


@pytest.fixture(scope="session", autouse=True)
def _seeded_database(app):  # noqa: ARG001 - fixture dependency keeps setup ordered
    init_db()
    with SessionLocal() as session:
        seed_all(session, reset=True)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session():
    with SessionLocal() as session:
        yield session

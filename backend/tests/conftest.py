"""
Test configuration. Points the app at an isolated on-disk SQLite database
(set via env var BEFORE any `app.*` module is imported, since settings are
read once at import time) and rebuilds the schema fresh before every test
function so tests can't leak state into one another.
"""
import os
from pathlib import Path

TEST_DB_PATH = Path(__file__).parent / "test_itops.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import seed_roles_and_permissions, seed_users  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seeded_roles(client):
    db = SessionLocal()
    try:
        return {name: role.id for name, role in seed_roles_and_permissions(db).items()}
    finally:
        db.close()


@pytest.fixture()
def seeded_users(client, seeded_roles):
    db = SessionLocal()
    try:
        from app import models

        roles = {r.name: r for r in db.query(models.Role).all()}
        users = seed_users(db, roles)
        return {name: user.id for name, user in users.items()}
    finally:
        db.close()

import os

os.environ["AXPLM_DATABASE_URL"] = "sqlite://"
os.environ["AXPLM_AUTH_MODE"] = "development"
os.environ["AXPLM_AI_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from axplm.database import Base, engine
from axplm.main import app
from axplm.storage import get_object_storage


class FakeObjectStorage:
    def __init__(self):
        self.requests = []

    def presigned_put(self, object_key, expires):
        self.requests.append((object_key, expires))
        return f"http://object-storage.test/{object_key}?signature=test"


@pytest.fixture(scope="session", autouse=True)
def schema():
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def clean_database(schema):
    yield
    with engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())


@pytest.fixture
def client():
    app.dependency_overrides[get_object_storage] = lambda: FakeObjectStorage()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.pop(get_object_storage, None)


@pytest.fixture
def admin_headers():
    return {"X-User-ID": "test-admin", "X-Roles": "admin"}

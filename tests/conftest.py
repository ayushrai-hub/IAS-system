"""Pytest fixtures."""
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client() -> TestClient:
    from ias.main import app

    return TestClient(app)

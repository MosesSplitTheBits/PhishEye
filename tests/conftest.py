"""Shared by all tests. pytest loads this file on its own."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from phisheye import history


@pytest.fixture(autouse=True)
def empty_database(monkeypatch):
    """Every test gets its own database in memory, so tests never touch the real history."""
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    monkeypatch.setattr(history, "engine", engine)
    history.create_tables.cache_clear()
    yield
    history.create_tables.cache_clear()

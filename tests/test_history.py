"""Tests for the scan history, with and without a working database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from phisheye import history
from phisheye.web import app

client = TestClient(app)
EMAIL = "From: PayPal <help@evil.example>\nSubject: Hello\n\nA private sentence."


@pytest.fixture
def database_down(monkeypatch):
    """Nothing listens on port 1, so every connection fails."""
    monkeypatch.setattr(history, "engine", create_engine("postgresql+psycopg://user@127.0.0.1:1/none"))


def test_history_starts_empty():
    assert "No scans yet" in client.get("/history").text


def test_scan_appears_in_the_history():
    client.post("/scan", data={"source": EMAIL})
    page = client.get("/history").text
    assert "Hello" in page
    assert 'href="/history/1"' in page


def test_text_without_a_sender_is_not_saved():
    client.post("/scan", data={"source": "just some random text"})
    assert "No scans yet" in client.get("/history").text


def test_newest_scan_comes_first():
    client.post("/scan", data={"source": "From: a@b.example\nSubject: First\n\nHi"})
    client.post("/scan", data={"source": "From: a@b.example\nSubject: Second\n\nHi"})
    page = client.get("/history").text
    assert page.index("Second") < page.index("First")


def test_saved_scan_shows_its_findings():
    client.post("/scan", data={"source": EMAIL})
    assert "Sender claims to be paypal" in client.get("/history/1").text


@pytest.mark.parametrize("scan_id", [999, 10**30])
def test_scan_that_does_not_exist(scan_id):
    assert client.get(f"/history/{scan_id}").status_code == 404


def test_email_body_is_not_saved():
    client.post("/scan", data={"source": EMAIL})
    with history.engine.connect() as connection:
        saved = "\n".join(connection.connection.iterdump())  # the whole database as text
    assert "Hello" in saved
    assert "A private sentence" not in saved


def test_scan_works_when_the_database_is_down(database_down):
    response = client.post("/scan", data={"source": EMAIL})
    assert response.status_code == 200
    assert "Sender claims to be paypal" in response.text
    assert "saved to the history" in response.text


def test_history_when_the_database_is_down(database_down):
    response = client.get("/history")
    assert response.status_code == 503
    assert "You can still scan emails" in response.text


def test_health_when_the_database_is_down(database_down):
    assert client.get("/health").status_code == 200

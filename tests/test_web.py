"""Tests for the website. TestClient sends requests without starting a server."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phisheye.web import MAX_EMAIL_BYTES, app

SAMPLES = Path(__file__).parent.parent / "samples"
client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_scan_page_has_a_form():
    assert 'action="/scan"' in client.get("/").text


def test_uploaded_phishing_email():
    raw = (SAMPLES / "phishing.txt").read_bytes()
    response = client.post("/scan", files={"file": ("phishing.txt", raw)})
    assert response.status_code == 200
    assert "Likely phishing" in response.text
    assert "Sender claims to be paypal" in response.text


def test_pasted_email():
    response = client.post("/scan", data={"source": (SAMPLES / "legitimate.txt").read_text()})
    assert "Low risk" in response.text


def test_nothing_sent():
    response = client.post("/scan", data={"source": "  "})
    assert response.status_code == 400
    assert "Choose a file or paste an email first." in response.text


@pytest.mark.parametrize("text", ["just some random text", "Subject: Hi\n\nNo sender here", "From:\nSubject: Hi\n\nEmpty sender"])
def test_text_without_a_sender(text):
    pasted = client.post("/scan", data={"source": text})
    uploaded = client.post("/scan", files={"file": ("note.txt", text.encode())})
    for response in (pasted, uploaded):
        assert response.status_code == 400
        assert "it has no sender" in response.text


def test_email_that_is_too_large():
    response = client.post("/scan", files={"file": ("big.eml", b"a" * (MAX_EMAIL_BYTES + 1))})
    assert response.status_code == 413


def test_html_in_an_email_is_shown_as_text():
    response = client.post("/scan", data={"source": "From: a@example.com\nSubject: <script>alert(1)</script>\n\nHi"})
    assert "<script>" not in response.text
    assert "&lt;script&gt;" in response.text


def test_log_names_the_checks_and_nothing_from_the_email(caplog):
    caplog.set_level("INFO", logger="uvicorn.error")
    client.post("/scan", data={"source": (SAMPLES / "phishing.txt").read_text()})
    assert caplog.messages == [
        "Scan finished: content/suspicious_wording, identity/spoofed_sender, links/hidden_link, "
        "links/ip_address_link, links/uncommon_domain_ending"
    ]

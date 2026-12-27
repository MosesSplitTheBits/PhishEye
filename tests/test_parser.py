from pathlib import Path

import pytest

from phisheye.models import Link
from phisheye.parser import parse_email

SAMPLES = Path(__file__).parent.parent / "samples"


def test_html_links_keep_both_the_url_and_the_visible_text():
    email = parse_email((SAMPLES / "phishing.txt").read_bytes())
    assert email.subject == "Urgent: your account will be suspended"
    assert email.links == [
        Link("http://192.0.2.15/paypal/login", "https://www.paypal.com/login"),
        Link("http://claim-refund.example.xyz/form", "Click here"),
    ]
    assert "unusual activity" in email.body


def test_plain_text_link_drops_the_full_stop_after_it():
    email = parse_email((SAMPLES / "legitimate.txt").read_bytes())
    assert [link.url for link in email.links] == ["https://www.example.com/notes/tuesday"]


def test_file_without_headers_is_all_body():
    email = parse_email(b"Dear customer: go to http://evil.example/login now")
    assert email.sender == ""
    assert email.body.startswith("Dear customer")
    assert [link.url for link in email.links] == ["http://evil.example/login"]


def test_file_that_starts_with_a_windows_mark():
    email = parse_email(b"\xef\xbb\xbfFrom: a@b.example\nSubject: Hi\n\nHello")
    assert email.sender == "a@b.example"
    assert email.subject == "Hi"


def test_link_in_both_html_and_plain_text_is_kept_once():
    email = parse_email(
        b"Subject: Hi\nContent-Type: multipart/alternative; boundary=XX\n\n"
        b"--XX\nContent-Type: text/plain\n\nGo to http://evil.example/login\n"
        b'--XX\nContent-Type: text/html\n\n<a href="http://evil.example/login">Click here</a>\n--XX--\n'
    )
    assert email.links == [Link("http://evil.example/login", "Click here")]


def test_unknown_character_set_does_not_crash():
    email = parse_email(b"Subject: Hi\nContent-Type: text/plain; charset=made-up\n\nHello there")
    assert "Hello there" in email.body


def test_body_includes_both_plain_text_and_html():
    email = parse_email(
        b"Subject: Hi\nContent-Type: multipart/alternative; boundary=XX\n\n"
        b"--XX\nContent-Type: text/plain\n\nMonthly newsletter\n"
        b"--XX\nContent-Type: text/html\n\n<p>Confirm your password</p>\n--XX--\n"
    )
    assert "Monthly newsletter" in email.body
    assert "Confirm your password" in email.body


def test_attachment_names_are_collected():
    email = parse_email(
        b"Subject: Hi\nContent-Type: multipart/mixed; boundary=XX\n\n"
        b"--XX\nContent-Type: text/plain\n\nSee attached\n"
        b'--XX\nContent-Type: application/pdf\nContent-Disposition: attachment; filename="invoice.pdf.exe"\n\nabc\n--XX--\n'
    )
    assert email.attachments == ["invoice.pdf.exe"]
    assert "See attached" in email.body


def test_broken_header_does_not_crash():
    email = parse_email(b'From: "\nSubject: Hi\n\nGo to http://evil.example/login')
    # Newer Python versions read this sender differently, so only the link is checked
    assert [link.url for link in email.links] == ["http://evil.example/login"]


@pytest.mark.parametrize("header, expected", [
    (b"", ""),
    (b"Authentication-Results: mx.example; spf=pass; dmarc=pass (p=REJECT)\n", "pass"),
    (b"Authentication-Results: mx.example; dmarc=fail\n", "fail"),
    (b"Authentication-Results: mx.example; spf=pass\n", "missing"),
    (b"Authentication-Results: mx.example; arc=pass (dmarc=pass)\n", "missing"),  # quotes another server
    (b"Authentication-Results: mx.example; dmarc=fail\nAuthentication-Results: fake; dmarc=pass\n", "fail"),
])
def test_dmarc_result(header, expected):
    assert parse_email(b"From: a@b.example\n" + header + b"\nHello").dmarc == expected

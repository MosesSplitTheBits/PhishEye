"""Tests for the suspicious links check."""

import pytest

from phisheye.checks import links
from phisheye.checks.links import check_links, has_uncommon_tld, is_ip_address, text_hides_real_host
from phisheye.models import Link, ParsedEmail


@pytest.fixture(autouse=True)
def fixed_tlds(monkeypatch):
    """Use a known list here, so the tests pass whichever TLDs you choose."""
    monkeypatch.setattr(links, "UNCOMMON_TLDS", {"xyz"})


@pytest.mark.parametrize("host, expected", [
    ("192.0.2.15", True),
    ("2001:db8::1", True),
    ("www.example.com", False),
    ("192.example.com", False),
    ("", False),
])
def test_is_ip_address(host, expected):
    assert is_ip_address(host) is expected


@pytest.mark.parametrize("host, expected", [
    ("prize.xyz", True),
    ("www.example.com", False),
    ("xyz.example.com", False),
    ("", False),
])
def test_has_uncommon_tld(host, expected):
    assert has_uncommon_tld(host) is expected


@pytest.mark.parametrize("text, url, expected", [
    ("https://www.paypal.com/login", "http://evil.xyz/login", True),
    ("www.paypal.com", "http://evil.xyz/login", True),
    ("www.paypal.com", "http://paypal.com.evil.xyz/login", True),
    ("Click here", "http://evil.xyz/login", False),
    ("paypal.com", "https://www.paypal.com/login", False),
    ("", "https://www.paypal.com/login", False),
    ("paypal.com", "https://login.paypal.com/", False),
    ("paypal.com", "http://evilpaypal.com/", True),
    ("dana@example.com", "mailto:dana@example.com", False),
    ("Unsubscribe.", "https://www.example.com/unsubscribe", False),
])
def test_text_hides_real_host(text, url, expected):
    assert text_hides_real_host(Link(url=url, text=text)) is expected


def test_check_links_reports_each_problem():
    email = ParsedEmail(links=[
        Link("http://192.0.2.15/login", "https://www.paypal.com/login"),  # IP + hidden host
        Link("http://prize.xyz/form", "Click here"),                      # uncommon TLD
    ])
    findings = check_links(email)
    assert [finding.check for finding in findings] == ["ip_address_link", "hidden_link", "uncommon_domain_ending"]
    assert all(finding.category == "links" for finding in findings)


def test_check_links_is_quiet_on_a_normal_link():
    email = ParsedEmail(links=[Link("https://www.example.com/notes", "https://www.example.com/notes")])
    assert check_links(email) == []


@pytest.mark.parametrize("url, expected", [
    ("evil.xyz/login", ["uncommon_domain_ending", "hidden_link"]),  # http:// is missing
    ("https://bit.ly/abc", ["short_link", "hidden_link"]),
    ("urlr.me/abc", ["short_link", "hidden_link"]),
    ("mailto:help@evil.xyz", []),
    ("#top", []),
])
def test_links_without_http_and_short_links(url, expected):
    findings = check_links(ParsedEmail(links=[Link(url, "www.paypal.com")]))
    assert [finding.check for finding in findings] == expected

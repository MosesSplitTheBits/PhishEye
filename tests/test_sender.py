"""Tests for the spoofed sender check."""

import pytest

from phisheye.checks.sender import check_sender, get_domain, get_words, is_real_domain
from phisheye.models import ParsedEmail


@pytest.mark.parametrize("sender, expected", [
    ("PayPal Support <help@paypa1.com>", "paypa1.com"),
    ("help@PayPal.com", "paypal.com"),
    ("", ""),
])
def test_get_domain(sender, expected):
    assert get_domain(sender) == expected


@pytest.mark.parametrize("domain, brand, expected", [
    ("paypal.com", "paypal", True),
    ("mail.paypal.com", "paypal", True),
    ("amazon.co.uk", "amazon", True),
    ("paypal.com.evil.xyz", "paypal", False),
    ("evilpaypal.com", "paypal", False),
    ("", "paypal", False),
])
def test_is_real_domain(domain, brand, expected):
    assert is_real_domain(domain, brand) is expected


@pytest.mark.parametrize("text, expected", [
    ("paypa1-security.com", ["paypal", "security", "com"]),
    ("G00gle Support", ["google", "support"]),
    ("pineapple.com", ["pineapple", "com"]),
    ("", []),
])
def test_get_words(text, expected):
    assert get_words(text) == expected


@pytest.mark.parametrize("sender, expected_findings", [
    ("PayPal <service@paypal.com>", 0),
    ("Support <help@paypa1.com>", 1),                # lookalike domain
    ("PayPal <john@random.xyz>", 1),                 # borrowed name
    ("PayPal, Inc. <john@random.xyz>", 1),
    ("PayPal <help@paypa1.com>", 1),                 # both, but still one brand
    ("Support <paypal.support@gmail.com>", 1),       # brand before the @
    ("Google <no-reply@youtube.com>", 0),            # a brand's second domain
    ("Support <service@paypal.com.evil.xyz>", 1),
    ("Fruit Shop <hello@pineapple.com>", 0),
    ("Ayelet Eden <notifications@careers.upwind.io>", 0),
    ("", 0),
])
def test_check_sender(sender, expected_findings):
    findings = check_sender(ParsedEmail(sender=sender))
    assert len(findings) == expected_findings
    assert all(finding.layer == "identity" for finding in findings)
    assert all(finding.check == "spoofed_sender" for finding in findings)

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
    ("Clalit-Health <info@random.fr>", 1),
    ("Clalit <info@mail.clalit.co.il>", 0),
    ("Fruit Shop <hello@pineapple.com>", 0),
    ("Ayelet Eden <notifications@careers.upwind.io>", 0),
    ("", 0),
])
def test_check_sender(sender, expected_findings):
    findings = check_sender(ParsedEmail(sender=sender))
    assert len(findings) == expected_findings
    assert all(finding.category == "identity" for finding in findings)
    assert all(finding.check == "spoofed_sender" for finding in findings)


@pytest.mark.parametrize("sender, reply_to, expected", [
    ("info@company.example", "secretary@gmail.com", ["private_reply_address"]),
    ("dana@gmail.com", "Dana <dana2@proton.me>", ["private_reply_address"]),
    ("info@company.example", "help@reply.company.example", []),  # another address of the company
    ("dana@gmail.com", "dana2@gmail.com", []),
    ("info@company.example", "", []),
])
def test_private_reply_address(sender, reply_to, expected):
    findings = check_sender(ParsedEmail(sender=sender, reply_to=reply_to))
    assert [finding.check for finding in findings] == expected


@pytest.mark.parametrize("dmarc, expected", [
    ("pass", []), ("fail", ["no_dmarc_pass"]), ("missing", ["no_dmarc_pass"]),
    ("", []),  # pasted text: no server checked it
])
def test_no_dmarc_pass(dmarc, expected):
    findings = check_sender(ParsedEmail(sender="info@company.example", dmarc=dmarc))
    assert [finding.check for finding in findings] == expected

"""Tests for the suspicious wording check."""

import pytest

from phisheye.checks.wording import check_wording, clean_text
from phisheye.models import ParsedEmail


def test_clean_text_joins_lines_and_lowercases():
    assert clean_text("Confirm  your\nPassword") == "confirm your password"


@pytest.mark.parametrize("subject, body, expected_findings", [
    ("Your account will be suspended", "Confirm your\npassword within 24 hours", 3),
    ("Final notice", "Act now", 1),                                   # two phrases, one kind
    ("חשבונך ייחסם", "יש לאמת את הפרטים תוך 24 שעות", 3),
    ("Good news", "You’ve been selected! Send a copy of your passport", 2),
    ("ברכות", "אשמח לעזרה עם הירושה שלי", 1),
    ("Password policy", "The new password rules are not urgent.", 0),
    ("סיכום פגישה", "הסיסמה לזום נשלחה אתמול. נתראה בעוד 24 שעות", 0),
    ("", "", 0),
])
def test_check_wording(subject, body, expected_findings):
    findings = check_wording(ParsedEmail(subject=subject, body=body))
    assert len(findings) == expected_findings
    assert all(finding.category == "content" for finding in findings)
    assert all(finding.check == "suspicious_wording" for finding in findings)

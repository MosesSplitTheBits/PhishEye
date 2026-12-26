"""Tests for the risk score and the verdict."""

import pytest

from phisheye.models import Finding
from phisheye.scoring import POINTS, get_score, get_verdict


@pytest.mark.parametrize("signs, expected", [
    ([], 0),
    (["uncommon_domain_ending"], 10),
    (["hidden_link", "ip_address_link"], 60),
    (["suspicious_wording", "suspicious_wording"], 15),  # the same sign counts once
    (list(POINTS), 100),                                 # adds up to 200, stops at 100
])
def test_get_score(signs, expected):
    findings = [Finding("any category", sign, "") for sign in signs]
    assert get_score(findings) == expected


@pytest.mark.parametrize("score, expected", [
    (0, "Low risk"), (24, "Low risk"),
    (25, "Suspicious"), (59, "Suspicious"),
    (60, "Likely phishing"), (100, "Likely phishing"),
])
def test_get_verdict(score, expected):
    assert get_verdict(score) == expected

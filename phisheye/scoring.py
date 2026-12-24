"""Turns the findings into a score from 0 to 100 and a verdict."""

from phisheye.models import Finding

# Points for each sign. The stronger the sign, the more it adds.
POINTS: dict[str, int] = {
    "hidden_link": 35,
    "spoofed_sender": 35,
    "dangerous_attachment": 35,
    "ip_address_link": 25,
    "private_reply_address": 20,
    "suspicious_wording": 15,
    "no_dmarc_pass": 15,
    "uncommon_domain_ending": 10,
    "short_link": 10,
}


def get_score(findings: list[Finding]) -> int:
    """Add up the points. Each sign counts once, and the total stops at 100."""
    signs = {finding.check for finding in findings}  # a set keeps each name once
    return min(100, sum(POINTS[sign] for sign in signs))


def get_verdict(score: int) -> str:
    """The risk level that the user sees."""
    if score >= 60:
        return "Likely phishing"
    if score >= 25:
        return "Suspicious"
    return "Low risk"

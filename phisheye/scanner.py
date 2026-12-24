"""Runs a whole scan. The command line and the website both use it."""

from phisheye.checks.attachments import check_attachments
from phisheye.checks.links import check_links
from phisheye.checks.sender import check_sender
from phisheye.checks.wording import check_wording
from phisheye.models import ScanResult
from phisheye.parser import parse_email
from phisheye.scoring import get_score, get_verdict

# Every check takes a ParsedEmail and returns a list of Findings.
CHECKS = [check_sender, check_links, check_attachments, check_wording]


def scan_email(raw: bytes) -> ScanResult:
    """Raw email in, result out: parse, run every check, then score."""
    email = parse_email(raw)
    findings = [finding for check in CHECKS for finding in check(email)]
    score = get_score(findings)
    return ScanResult(email.sender, email.subject, score, get_verdict(score), findings)

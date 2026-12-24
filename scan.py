"""Command line entry point: python scan.py samples/phishing.txt"""

import sys
from pathlib import Path

from phisheye.checks.attachments import check_attachments
from phisheye.checks.links import check_links
from phisheye.checks.sender import check_sender
from phisheye.checks.wording import check_wording
from phisheye.parser import parse_email
from phisheye.scoring import get_score, get_verdict

# Every check takes a ParsedEmail and returns a list of Findings.
CHECKS = [check_links, check_sender, check_wording, check_attachments]


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scan.py <email file>")
        return 2

    path = Path(sys.argv[1])
    try:
        raw = path.read_bytes()
    except OSError as error:
        print(f"Could not read {path}: {error.strerror}")
        return 2

    email = parse_email(raw)
    findings = [finding for check in CHECKS for finding in check(email)]

    print(f"From:    {email.sender or '(none)'}")
    print(f"Subject: {email.subject or '(none)'}")
    score = get_score(findings)
    print(f"Risk score: {score}/100, {get_verdict(score)}")
    print(f"Indicators found: {len(findings)}")
    for finding in findings:
        print(f"  - [{finding.layer}/{finding.check}] {finding.description}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

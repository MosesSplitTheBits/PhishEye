"""Command line entry point: python scan.py samples/phishing.txt"""

import sys
from pathlib import Path

from phisheye.scanner import scan_email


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

    result = scan_email(raw)
    print(f"From:    {result.sender or '(none)'}")
    print(f"Subject: {result.subject or '(none)'}")
    print(f"Risk score: {result.score}/100, {result.verdict}")
    print(f"Indicators found: {len(result.findings)}")
    for finding in result.findings:
        print(f"  - [{finding.category}/{finding.check}] {finding.description}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

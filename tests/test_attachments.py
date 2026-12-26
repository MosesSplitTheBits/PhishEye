"""Tests for the dangerous attachments check."""

import pytest

from phisheye.checks.attachments import check_attachments, find_danger
from phisheye.models import ParsedEmail


@pytest.mark.parametrize("file_name, expected", [
    ("invoice.pdf.exe", "is a program disguised as a document"),
    ("Invoice.PDF   .exe", "is a program disguised as a document"),  # spaces push .exe out of sight
    ("setup.exe", "can run code"),
    ("report.v2.js", "can run code"),
    ("budget.xlsm", "is an Office file that can contain macros"),
    ("invoice.pdf", ""),
    ("notes.exe.pdf", ""),                                           # opens as a PDF
    ("exe", ""),
    ("", ""),
])
def test_find_danger(file_name, expected):
    assert find_danger(file_name) == expected


def test_check_attachments_reports_each_dangerous_file():
    findings = check_attachments(ParsedEmail(attachments=["invoice.pdf.exe", "budget.xlsm", "photo.jpg"]))
    assert len(findings) == 2
    assert all(finding.category == "attachments" for finding in findings)
    assert all(finding.check == "dangerous_attachment" for finding in findings)

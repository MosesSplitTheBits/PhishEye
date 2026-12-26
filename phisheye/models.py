"""The data that moves through the app. A dataclass is like a Java record."""

from dataclasses import dataclass, field


@dataclass
class Link:
    url: str   # where the link really goes
    text: str  # what the reader sees


@dataclass
class ParsedEmail:
    sender: str = ""
    reply_to: str = ""  # where an answer goes, if not back to the sender
    dmarc: str = ""     # what the mail server decided: "pass", "fail", "missing", or "" if not checked
    subject: str = ""
    body: str = ""
    links: list[Link] = field(default_factory=list)
    attachments: list[str] = field(default_factory=list)  # file names only


@dataclass
class Finding:
    """One indicator that a check found."""
    category: str     # which part of the email: "identity", "links", "attachments" or "content"
    check: str        # which check found it, e.g. "hidden_link"
    description: str  # why it is suspicious, in words a user understands


@dataclass
class ScanResult:
    """What the user sees. It leaves out the email body on purpose, for privacy."""
    sender: str
    subject: str
    score: int
    verdict: str
    findings: list[Finding]

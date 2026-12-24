"""Check 3: suspicious wording."""

from phisheye.models import Finding, ParsedEmail

# Whole phrases, because single words like "password" are common in honest emails.
PHRASES: dict[str, list[str]] = {
    "pressure": [
        "within 24 hours", "act now", "immediate action required", "final notice",
        "תוך 24 שעות", "נדרשת פעולה מיידית",
    ],
    "threat": [
        "will be suspended", "will be closed", "has been locked", "unusual activity",
        "חשבונך ייחסם", "חשבונך הוגבל", "החשבון שלך ייחסם",
    ],
    "request for details or money": [
        "confirm your password", "confirm your details", "verify your account", "update your payment",
        "לאמת את הפרטים", "עדכון פרטי האשראי", "להזין את הסיסמה",
    ],
}


def clean_text(text: str) -> str:
    """Lowercase, with every line break or run of spaces turned into one space."""
    return " ".join(text.lower().split())


def check_wording(email: ParsedEmail) -> list[Finding]:
    """At most one Finding for each kind of phrase."""
    findings: list[Finding] = []
    text = clean_text(email.subject + " " + email.body)
    for kind, phrases in PHRASES.items():
        for phrase in phrases:
            if phrase in text:
                findings.append(Finding("content", "suspicious_wording", f"Wording shows {kind}: '{phrase}'"))
                break  # one phrase of this kind is enough
    return findings

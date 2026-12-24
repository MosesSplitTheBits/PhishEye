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
        "copy of your passport", "copy of your id", "צילום דרכון", "עותק של הדרכון", "צילום תעודת זהות",
    ],
    "a promise of money or a prize": [
        "you have won", "you've won", "you have been selected", "you've been selected", "claim your prize",
        "next of kin", "my inheritance", "זכית בפרס", "נבחרת לזכות", "הירושה שלי",
    ],
}


def clean_text(text: str) -> str:
    """Lowercase, with straight apostrophes and single spaces."""
    return " ".join(text.lower().replace("’", "'").split())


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

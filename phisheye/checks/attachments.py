"""Check 4: dangerous attachments. It looks only at file names and never opens a file."""

from phisheye.models import Finding, ParsedEmail

# Files that can run code when opened. Gmail and Outlook block all of these too:
# https://support.google.com/mail/answer/6590
RUNS_CODE = {"exe", "scr", "bat", "cmd", "msi", "js", "jse", "vbs", "vbe", "wsf", "hta", "ps1", "lnk", "jar"}

# Office files that can carry macros, which are small programs inside the document.
HAS_MACROS = {"docm", "dotm", "xlsm", "xltm", "pptm"}

# Harmless-looking endings that attackers put before the real one.
LOOKS_SAFE = {"pdf", "doc", "docx", "xls", "xlsx", "jpg", "png", "txt"}


def get_endings(file_name: str) -> list[str]:
    """'Invoice.pdf.exe' -> ['pdf', 'exe']. Empty list if the name has no ending."""
    parts = file_name.lower().strip(" .").split(".")
    return [part.strip() for part in parts[1:]]


def find_danger(file_name: str) -> str:
    """Why the file is dangerous, or an empty string if nothing was found."""
    endings = get_endings(file_name)
    if not endings:
        return ""
    *earlier, last = endings  # the last ending is the real one
    if last in RUNS_CODE and LOOKS_SAFE.intersection(earlier):
        return "is a program disguised as a document"
    if last in RUNS_CODE:
        return "can run code"
    if last in HAS_MACROS:
        return "is an Office file that can contain macros"
    return ""


def check_attachments(email: ParsedEmail) -> list[Finding]:
    """At most one Finding for each attached file."""
    findings: list[Finding] = []
    for file_name in email.attachments:
        danger = find_danger(file_name)
        if danger:
            findings.append(Finding("attachments", "dangerous_attachment", f"Attachment {danger}: {file_name}"))
    return findings

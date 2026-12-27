"""Check 2: who really sent the email."""

import re

from phisheye.models import Finding, ParsedEmail

# Brands that phishing often imitates, with the domains they really use. Microsoft's list:
# https://learn.microsoft.com/en-us/troubleshoot/azure/general/email-domains-support-agent
BRANDS: dict[str, set[str]] = {
    "paypal": {"paypal.com"},
    "amazon": {"amazon.com", "amazon.co.uk", "amazon.de"},
    "apple": {"apple.com"},
    "google": {"google.com", "youtube.com"},
    "microsoft": {"microsoft.com", "microsoftsupport.com", "office365support.com"},
    "netflix": {"netflix.com"},
    "clalit": {"clalit.co.il"},
    "leumi": {"leumi.co.il", "bankleumi.co.il", "bll.co.il"},
    "isracard": {"isracard.co.il"},
}

# Anyone can open a mailbox here, so a company has no reason to get its answers there.
FREE_MAILBOXES: set[str] = {
    "gmail.com", "outlook.com", "hotmail.com", "yahoo.com", "icloud.com", "proton.me", "protonmail.com",
}


def get_domain(sender: str) -> str:
    """'PayPal Support <help@paypa1.com>' -> 'paypa1.com'."""
    return sender.split("@")[-1].strip(" >").lower()


def is_real_domain(domain: str, brand: str) -> bool:
    """True if the domain is one of the brand's own, or a subdomain of one."""
    for real_domain in BRANDS[brand]:
        if domain == real_domain or domain.endswith("." + real_domain):
            return True
    return False


def get_words(text: str) -> list[str]:
    """'paypa1-security.com' -> ['paypal', 'security', 'com']."""
    text = text.lower().replace("1", "l").replace("0", "o")
    return re.findall(r"[a-z]+", text)  # every run of letters


def check_sender(email: ParsedEmail) -> list[Finding]:
    """Brands the sender imitates, answers that go to a private mailbox, and a missing DMARC pass."""
    findings: list[Finding] = []
    domain = get_domain(email.sender)
    words = get_words(email.sender)  # the whole line: name and address
    for brand in BRANDS:
        if brand in words and not is_real_domain(domain, brand):
            findings.append(Finding("identity", "spoofed_sender", f"Sender claims to be {brand}, but the address is at {domain}"))

    reply_domain = get_domain(email.reply_to)
    if reply_domain in FREE_MAILBOXES and reply_domain != domain:
        findings.append(Finding("identity", "private_reply_address", f"Sent from {domain}, but answers go to a mailbox at {reply_domain}"))

    if email.dmarc not in ("", "pass"):  # empty means that no server checked, for example pasted text
        findings.append(Finding("identity", "no_dmarc_pass", f"Nothing confirms that the email is really from {domain} (DMARC: {email.dmarc})"))
    return findings

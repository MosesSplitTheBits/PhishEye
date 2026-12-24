"""Check 2: spoofed senders."""

import re

from phisheye.models import Finding, ParsedEmail

# Brands that phishing often imitates, with the domains they really use.
BRANDS: dict[str, set[str]] = {
    "paypal": {"paypal.com"},
    "amazon": {"amazon.com", "amazon.co.uk", "amazon.de"},
    "apple": {"apple.com"},
    "google": {"google.com", "youtube.com"},
    "microsoft": {"microsoft.com", "microsoftsupport.com", "office365support.com"},
    "netflix": {"netflix.com"},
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
    """One Finding for each brand the sender mentions without using its real domain."""
    findings: list[Finding] = []
    domain = get_domain(email.sender)
    words = get_words(email.sender)  # the whole line: name and address
    for brand in BRANDS:
        if brand in words and not is_real_domain(domain, brand):
            findings.append(Finding("identity", "spoofed_sender", f"Sender claims to be {brand}, but the address is at {domain}"))
    return findings

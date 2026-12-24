"""Check 1: suspicious links."""
import ipaddress
import re
from urllib.parse import urlparse

from phisheye.models import Finding, Link, ParsedEmail

# Endings phishing uses often, but honest sites use them too, so a match is only a weak sign.
# Source (May-July 2026): https://www.cybercrimeinfocenter.org/phishing-activity-quarter-over-quarter-tlds-may-july-2026
UNCOMMON_TLDS: set[str] = {
    # High phishing rate: many phishing domains relative to the size of the ending
    "icu", "cfd", "garden", "xin", "cyou", "sbs", "win",
    # High number of phishing domains
    "top", "xyz", "shop", "vip", "bond", "click",
}

# Services that replace a long link with a short one, which hides where it leads.
# Source for the first five: https://cofense.com/blog/the-6-url-shorteners-you-didn-t-know-were-helping-hackers
SHORTENERS: set[str] = {"t.ly", "tinyurl.com", "rebrand.ly", "is.gd", "goo.su", "bit.ly", "urlr.me"}


def get_host(url: str) -> str:
    """'https://www.example.com/login' -> 'www.example.com'. Empty string if there is no host."""
    if re.match(r"[\w-]+(\.[\w-]+)+", url):  # starts with a name like evil.xyz, so http:// is missing
        url = "http://" + url
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def is_ip_address(host: str) -> bool:
    """True for hosts like '192.168.4.20'. Real companies link to names, not numbers."""
    try:
        ipaddress.ip_address(host)
        #Got here if didnt throw
        return True
    except ValueError:
        return False


def has_uncommon_tld(host: str) -> bool:
    """True if the last part of the host ('xyz' in 'prize.xyz') is in UNCOMMON_TLDS."""
    last_part = host.split(".")[-1]
    return last_part in UNCOMMON_TLDS


def text_hides_real_host(link: Link) -> bool:
    """True if the visible text names one site but the link goes to another.

    Example: the reader sees 'www.paypal.com' but the url is 'http://evil.xyz/login'.
    """
    text = link.text.rstrip(".")
    if " " in text or "." not in text:
        return False  # text like 'Click here' names no site

    if "://" not in text:
        text = "http://" + text  # get_host needs it to find the host

    shown_host = get_host(text).removeprefix("www.")
    real_host = get_host(link.url).removeprefix("www.")
    if real_host == "":
        return False  # mailto: and similar links go to no site

    # login.paypal.com belongs to paypal.com, but paypal.com.evil.xyz does not.
    same_site = real_host == shown_host or real_host.endswith("." + shown_host)
    return not same_site


def check_links(email: ParsedEmail) -> list[Finding]:
    """Run every test on every link and return one Finding per problem."""
    findings: list[Finding] = []
    for link in email.links:
        host = get_host(link.url)
        if is_ip_address(host):
            findings.append(Finding("links", "ip_address_link", f"Link goes to an IP address: {link.url}"))
        if has_uncommon_tld(host):
            findings.append(Finding("links", "uncommon_domain_ending", f"Link uses an uncommon domain ending: {link.url}"))
        if host.removeprefix("www.") in SHORTENERS:
            findings.append(Finding("links", "short_link", f"Short link hides where it leads: {link.url}"))
        if text_hides_real_host(link):
            findings.append(Finding("links", "hidden_link", f"Link text shows '{link.text}' but goes to {link.url}"))
    return findings

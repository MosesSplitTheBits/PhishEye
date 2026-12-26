"""Turns the raw bytes of an email file into a ParsedEmail."""

import re
from codecs import BOM_UTF8
from email import message_from_bytes, policy

from bs4 import BeautifulSoup

from phisheye.models import Link, ParsedEmail

#Pattern to find address in the plain-text part of email
URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


def parse_email(raw: bytes) -> ParsedEmail:
    raw = raw.removeprefix(BOM_UTF8)  # invisible mark some Windows programs add, it hides the first header
    message = message_from_bytes(raw, policy=policy.default)

    # A file with only the body text has no headers, so treat all of it as body.
    if not any(name in message for name in ("From", "To", "Subject", "Date")):
        return read_as_text(raw)
    try:
        return read_message(message)
    except Exception:  # Python's email library fails in several ways on broken headers
        return read_as_text(raw)


def read_as_text(raw: bytes) -> ParsedEmail:
    """A simpler way to read a file that isn't a proper email."""
    text = raw.decode("utf-8", errors="replace")
    sender = re.search(r"^From:(.*)", text, re.IGNORECASE | re.MULTILINE)
    return ParsedEmail(sender=sender[1].strip() if sender else "", body=text, links=links_in_text(text))


def read_message(message) -> ParsedEmail:
    # Many emails carry the same message twice: as plain text and as HTML.
    plain_text = read_part(message.get_body(preferencelist=("plain",)))
    html = BeautifulSoup(read_part(message.get_body(preferencelist=("html",))), "html.parser")

    links = links_in_html(html)
    html_urls = {link.url for link in links}
    for link in links_in_text(plain_text):
        if link.url not in html_urls:
            links.append(link)

    return ParsedEmail(
        sender=str(message.get("From", "")),
        reply_to=str(message.get("Reply-To", "")),
        dmarc=dmarc_result(message),
        subject=str(message.get("Subject", "")),
        body=(plain_text + "\n" + html.get_text()).strip(),
        links=links,
        attachments=attachment_names(message),
    )


def dmarc_result(message) -> str:
    """The DMARC result that the receiving mail server wrote in the email."""
    header = message.get("Authentication-Results")  # the first one is from the last server, ours
    if header is None:
        return ""
    without_comments = re.sub(r"\([^)]*\)", "", str(header))  # (...) can quote other servers
    result = re.search(r"\bdmarc=(\w+)", without_comments)
    return result[1].lower() if result else "missing"


def attachment_names(message) -> list[str]:
    """The file name of every part that has one. walk() also visits parts inside other parts."""
    return [part.get_filename() for part in message.walk() if part.get_filename()]


def links_in_html(html: BeautifulSoup) -> list[Link]:
    """One Link for every <a href="url">text</a>."""
    return [Link(url=a["href"].strip(), text=a.get_text().strip()) for a in html.find_all("a", href=True)]


def links_in_text(text: str) -> list[Link]:
    """One Link for every http(s) address, without the punctuation after it."""
    urls = [url.rstrip(".,;:!?)]") for url in URL_PATTERN.findall(text)]
    return [Link(url=url, text=url) for url in urls]


def read_part(part) -> str:
    """The text of one part of the email. Empty string if the email doesn't have that part."""
    if part is None:
        return ""
    try:
        return part.get_content()
    except LookupError:  # the email names a character set Python doesn't know
        return part.get_payload(decode=True).decode("utf-8", errors="replace")

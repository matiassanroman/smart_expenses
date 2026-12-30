"""Email retrieval and extraction of expenses."""

import email
import logging
import re
from email.utils import parsedate_to_datetime
from typing import List, Optional

from config.settings import SEARCH_FROM, SEARCH_SUBJECT, SEARCH_SUBJECT_2

from utils.connection import establish_connection, login, logout
from utils.parser import UNKNOWN_DETAIL, parse_body, parse_date

logger = logging.getLogger(__name__)


def _get_bodies_from_message(msg) -> List[str]:
    """
    Return the text bodies of an email.message.Message, text/plain ones first.
    """
    plain, html = [], []
    for part in msg.walk():
        content_type = part.get_content_type()
        if content_type not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True)
        if not payload:
            continue
        try:
            text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
        except LookupError:  # Unknown charset
            text = payload.decode("utf-8", errors="replace")
        (plain if content_type == "text/plain" else html).append(text)
    return plain + html


def parse_message(msg) -> Optional[dict]:
    """
    Extract the expense from an email, trying each body until one is complete.
    """
    date = parse_date(msg.get("Date", ""))
    partial = None
    for body in _get_bodies_from_message(msg):
        parsed = parse_body(date, body)
        if parsed and parsed["detalle"] != UNKNOWN_DETAIL:
            return parsed
        partial = partial or parsed
    return partial


def _sort_key(msg, expense: dict) -> tuple:
    """
    Order by day and then by time. The mailbox order is not reliable: an email
    moved back to the inbox goes last, even if it is old.
    """
    try:
        timestamp = parsedate_to_datetime(msg.get("Date", "")).timestamp()
    except (TypeError, ValueError):
        timestamp = 0.0
    return expense["fecha"], timestamp


def _find_mailbox(imap) -> str:
    """
    Return Gmail's "All Mail" folder, which also has the archived and labelled
    emails, or the inbox if the server has no such folder.

    It is found by its \\All flag because its name depends on the language.
    """
    status, folders = imap.list()
    if status == "OK":
        for folder in folders:
            match = re.match(rb'\(([^)]*)\) (?:"[^"]*"|NIL) (.+)$', folder or b"")
            if match and b"\\All" in match.group(1).split():
                return match.group(2).decode("ascii")
    return "INBOX"


def retrieve_expenses(
    since_date: str,
    next_date: str,
    from_filter: str = SEARCH_FROM,
    subject_filter: str = SEARCH_SUBJECT,
    subject_filter_2: str = SEARCH_SUBJECT_2
) -> List[dict]:
    """
    Connects to IMAP, searches emails and returns a list of expense dicts.
    Sorted by date, oldest first.
    Each dict contains keys: 'fecha', 'importe', 'detalle' (or empty strings if missing).
    """
    imap = establish_connection()
    if imap is None:
        logger.error("Could not establish IMAP connection.")
        return []

    login_resp_code, login_resp = login(imap)
    if login_resp_code is None:
        logger.error("Login failed; aborting email retrieval.")
        return []

    try:
        status, _ = imap.select(_find_mailbox(imap))
        if status != "OK":
            logger.error("Could not open the mailbox: %s", status)
            return []

        criteria = (
            f'FROM "{from_filter}" '
            f'OR (SUBJECT "{subject_filter}") (SUBJECT "{subject_filter_2}") '
            f'SINCE {since_date} BEFORE {next_date}'
        )
        status, data = imap.search(None, criteria)

        if status != "OK":
            logger.error("IMAP search failed: %s", status)
            return []

        mail_ids = data[0].split()
        expenses = []
        for mail_id in mail_ids:
            status, fetch_data = imap.fetch(mail_id, "(RFC822)")
            if status != "OK" or not fetch_data:
                logger.warning("Failed to fetch mail id %s", mail_id)
                continue
            
            raw_email = fetch_data[0][1]
            msg = email.message_from_bytes(raw_email)
            
            parsed = parse_message(msg)
            if not parsed:
                logger.warning("Expense NOT extracted from email id %s", mail_id.decode())
                continue
            if parsed["detalle"] == UNKNOWN_DETAIL:
                logger.warning("Merchant not identified in email id %s", mail_id.decode())
            expenses.append((_sort_key(msg, parsed), parsed))

        logger.info("Emails found: %s, expenses extracted: %s", len(mail_ids), len(expenses))

        expenses.sort(key=lambda item: item[0])
        return [expense for _, expense in expenses]
    finally:
        logout(imap)

# If you want quick local testing:
if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    since_date = "01-Jan-2025"
    next_date = "02-Jan-2025"
    retrieve_expenses(since_date, next_date)

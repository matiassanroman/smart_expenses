"""Email parsing utilities."""

from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

UNKNOWN_DETAIL = "SIN IDENTIFICAR"

AMOUNT_PATTERN = re.compile(r"(\d[\d.,]*)\s*(?:EUR\b|euros?\b|€)", re.IGNORECASE)

# Each pattern relies only on the words around the merchant, not on the whole
# sentence. They run on clean text (no HTML), where "\n" separates paragraphs.
DETAIL_PATTERNS = [
    # "... por parte de COMERCIO UNO con la tarjeta ..."
    re.compile(r"\bpor parte de\s+([^\n]+?)\s+(?:con|en)\s+(?:la|tu)\s+tarjeta\b", re.IGNORECASE),
    # "... COMERCIO UNO ha realizado una retención de ..."
    re.compile(r"\bque\s+(?!se\s)([^\n]+?)\s+ha\s+(?:realizado|efectuado|hecho)\b", re.IGNORECASE),
    # "... tarjeta terminada en 1234 en COMERCIO UNO."
    re.compile(
        r"\btarjeta\b[^\n]{0,40}?\d{4}\s+en\s+([^\n]+?)"
        r"\s*(?:\.\s+(?:Consulta todos|Para m[aá]s)\b|\n|$)",
        re.IGNORECASE,
    ),
]


class _TextExtractor(HTMLParser):
    """Collect the visible text of an HTML document."""

    BREAK_TAGS = {"br", "p", "div", "td", "tr", "table", "li", "h1", "h2", "h3"}
    HIDDEN_TAGS = {"style", "script", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.chunks = []
        self._hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.HIDDEN_TAGS:
            self._hidden += 1
        elif tag in self.BREAK_TAGS:
            self.chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in self.HIDDEN_TAGS:
            self._hidden = max(0, self._hidden - 1)
        elif tag in self.BREAK_TAGS:
            self.chunks.append("\n")

    def handle_data(self, data):
        if not self._hidden:
            # Line breaks in the HTML source are just spaces
            self.chunks.append(re.sub(r"\s+", " ", data))


def clean_text(body: str) -> str:
    """
    Convert a plain text or HTML body to clean text, one paragraph per line.

    The format is detected from the content because the bank sends HTML inside
    the text/plain part.
    """
    if re.search(r"<(?:/?[a-z][a-z0-9]*\b[^>]*|!--.*?--)>", body, re.IGNORECASE | re.DOTALL):
        extractor = _TextExtractor()
        extractor.feed(body)
        extractor.close()
        paragraphs = "".join(extractor.chunks).split("\n")
    else:
        # In plain text a single line break may be just line wrapping
        paragraphs = re.split(r"\r?\n[ \t]*\r?\n", body)

    lines = (re.sub(r"\s+", " ", paragraph).strip() for paragraph in paragraphs)
    return "\n".join(line for line in lines if line)


def _normalize_amount(raw: str) -> str:
    """
    Convert "25,92", "1.234,56" or "1,234.56" to a float-compatible string.
    """
    raw = raw.rstrip(".,")
    decimals = re.search(r"[.,](\d{1,2})$", raw)
    integer = raw[: decimals.start()] if decimals else raw
    integer = re.sub(r"[.,]", "", integer)
    return f"{integer}.{decimals.group(1)}" if decimals else integer


def parse_body(date: str, body: str) -> Optional[dict]:
    """
    Parse the body of an email to extract date, amount and detail.

    Returns None if there is no amount. If only the merchant is missing, the
    expense is kept with UNKNOWN_DETAIL so that it is not lost.
    """
    if not body:
        logger.debug("No body.")
        return None

    text = clean_text(body)

    match_amount = AMOUNT_PATTERN.search(text)
    if not match_amount:
        logger.debug("No amount found in body.")
        return None

    detail = UNKNOWN_DETAIL
    for pattern in DETAIL_PATTERNS:
        match_detail = pattern.search(text)
        if match_detail:
            detail = match_detail.group(1).strip(" .,") or UNKNOWN_DETAIL
            break

    result_body = {
        "fecha": date,
        "importe": _normalize_amount(match_amount.group(1)),
        "detalle": detail,
    }

    return result_body


def parse_date(date: str):
    """
    Convert RFC2822 date header to YYYY-MM-DD format. Returns empty string on failure.
    """
    try:
        date_obj = parsedate_to_datetime(date).strftime("%Y-%m-%d")
        return date_obj
    except Exception:
        logger.warning("Failed to parse date header.")
        return ""

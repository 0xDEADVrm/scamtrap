"""Pattern-based identifier extraction. Every hit can be traced to message text."""
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import config

KINDS = ("phone", "upi", "bank", "ifsc", "url", "email")
KNOWN_UPI = {
    "okaxis", "oksbi", "okhdfcbank", "okicici", "ybl", "ibl", "axl", "paytm", "ptsbi",
    "ptaxis", "pthdfc", "ptyes", "apl", "upi", "sbi", "icici", "hdfcbank", "axisbank",
    "kotak", "indianbank", "iob", "demoupi",
}
# Hosts used by many unrelated people: two cases sharing one of these are linked
# only when the whole URL matches.
SHARED_HOSTS = {"bit.ly", "tinyurl.com", "t.me", "wa.me", "forms.gle", "docs.google.com",
                "drive.google.com", "youtube.com", "chat.whatsapp.com"}

URL = re.compile(
    r"(?:h(?:tt|xx)ps?://|www\.)[^\s<>\"']+"
    r"|(?<![@\w.-])(?:[a-z0-9-]+\.)+(?:com|in|org|net|info|xyz|top|online|site|shop|app|ly|me|example)\b(?:/[^\s<>\"']*)?",
    re.I)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@(?:[a-z0-9-]+\.)+[a-z]{2,}\b", re.I | re.A)
UPI = re.compile(r"(?<![\w.-])[a-z0-9][a-z0-9._-]{1,60}@[a-z][a-z0-9]{1,30}(?![a-z0-9])", re.I)
IFSC = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.I | re.A)
BANK = re.compile(
    r"(?:\ba\s?/\s?c\b|\bacc?t?\b|\baccount\b|கணக்கு)([^\d]{0,40})(\d(?:[ -]?\d){8,17})(?!\d)", re.I)
NOT_BANK = re.compile(r"call|phone|mobile|whatsapp|contact|அழை|தொலைபேசி|[.!?]\s", re.I)


@dataclass(frozen=True)
class Hit:
    kind: str
    value: str
    confidence: float
    source: str = "pattern"

    @property
    def link_key(self) -> str:
        if self.kind == "url":
            host = (urlsplit(self.value).hostname or self.value).removeprefix("www.")
            return self.value if host in SHARED_HOSTS else host
        return self.value


def normalise(text: str) -> str:
    """Fold full-width forms, non-ASCII digits, invisible characters and (at)."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if c not in "\u200b\u2060\ufeff")
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c for c in text)
    return re.sub(r"\s*[\[(]\s*at\s*[\])]\s*", "@", text, flags=re.I)


def digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def clean_url(raw: str) -> str:
    url = re.sub(r"^hxxp", "http", raw.rstrip(".,;:!?)]}'\""), flags=re.I)
    if not re.match(r"https?://", url, re.I):
        url = "http://" + url
    try:
        p = urlsplit(url)
        return f"{p.scheme.lower()}://{p.netloc.lower()}{p.path.rstrip('/')}" + (f"?{p.query}" if p.query else "")
    except ValueError:
        return url


def extract(text: str) -> list[Hit]:
    text = normalise(text)
    hits: dict[tuple[str, str], Hit] = {}

    def add(kind, value, conf):
        hits.setdefault((kind, value), Hit(kind, value, conf))

    def take(rx, fn):
        # Blank out what was matched so one string is never reported as two kinds.
        nonlocal text

        def sub(m):
            return " ; " if fn(m) is not False else m.group(0)
        text = rx.sub(sub, text)

    take(EMAIL, lambda m: add("email", m.group(0).lower(), 0.9))
    take(URL, lambda m: add("url", clean_url(m.group(0)),
                            0.95 if re.match(r"h|www", m.group(0), re.I) else 0.75))
    take(UPI, lambda m: add("upi", m.group(0).lower(),
                            0.95 if m.group(0).split("@")[1].lower() in KNOWN_UPI else 0.7))
    take(IFSC, lambda m: add("ifsc", m.group(0).upper(), 0.95))

    def bank(m):
        if NOT_BANK.search(m.group(1)):
            return False
        add("bank", digits(m.group(2)), 0.85)
    take(BANK, bank)

    first = "5-9" if config.DEMO_MODE else "6-9"
    phone = re.compile(rf"(?<![\d@])(?:(?:\+|00)?91[\s-]?|0)?([{first}]\d(?:[\s-]?\d){{8}})(?![\d]|[\s-]\d)")
    take(phone, lambda m: add("phone", "+91" + digits(m.group(1)), 0.9))
    return list(hits.values())


def grounded(kind: str, value: str, text: str) -> Hit | None:
    """Accept a model-suggested identifier only if the message really contains it."""
    text = normalise(text)
    value = normalise(value).strip()
    if kind in ("phone", "bank"):
        d = digits(value)
        if kind == "phone":
            d = d[-10:]
            ok = len(d) == 10
        else:
            ok = 9 <= len(d) <= 18
        if ok and d in digits(text):
            return Hit(kind, "+91" + d if kind == "phone" else d, 0.6, "model")
        return None
    if kind not in KINDS or len(value) < 4 or value.lower() not in text.lower():
        return None
    value = clean_url(value) if kind == "url" else value.upper() if kind == "ifsc" else value.lower()
    return Hit(kind, value, 0.6, "model")

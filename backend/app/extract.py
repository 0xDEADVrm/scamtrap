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


DIGIT_WORDS = {w: d for d, words in enumerate([
    "zero poojiyam poojyam பூஜ்யம் பூஜ்ஜியம்", "one onnu ondru ஒன்று ஒண்ணு", "two rendu irandu இரண்டு ரெண்டு",
    "three moonu moondru மூன்று மூணு", "four naalu naangu நான்கு நாலு", "five anju aindhu ஐந்து அஞ்சு",
    "six aaru ஆறு", "seven ezhu ஏழு", "eight ettu எட்டு", "nine ombadhu onbadhu ஒன்பது"]) for w in words.split()}
_WORD = "|".join(sorted(DIGIT_WORDS, key=len, reverse=True))
_UNIT = rf"(?:(?:double|triple)\s+)?(?:(?:{_WORD})(?![\w\u0B80-\u0BFF])|\d+)"
SPELLED = re.compile(rf"(?<![\w\u0B80-\u0BFF]){_UNIT}(?:[\s,-]+{_UNIT})+", re.I)
_HANDLES = "|".join(sorted(KNOWN_UPI - {"upi", "sbi", "icici", "kotak", "apl"}, key=len, reverse=True))


def spelled_to_digits(text: str, shortest: int = 9) -> str:
    """Turn "five five double zero ..." into digits when the run is long enough."""
    def sub(m):
        if not re.search(rf"{_WORD}", m.group(0), re.I):
            return m.group(0)
        out, repeat = "", 1
        for w in re.split(r"[\s,-]+", m.group(0).lower()):
            if w in ("double", "triple"):
                repeat = 2 if w == "double" else 3
                continue
            out += (str(DIGIT_WORDS[w]) if w in DIGIT_WORDS else w) * repeat
            repeat = 1
        return out if len(out) >= shortest else m.group(0)
    return SPELLED.sub(sub, text)


def undisguise(text: str) -> str:
    """Undo common ways of hiding a number or UPI ID. Used only for a second pass."""
    text = spelled_to_digits(text)
    text = re.sub(r"\s*[\[(]\s*dot\s*[\])]\s*", ".", text, flags=re.I)
    # "a.b at okaxis" is a UPI ID, "meet me at paytm office" is not.
    text = re.sub(rf"(\w+[\s-]+dot[\s-]+\w+|(?=[\w.]*[._\d])[\w.]{{4,}})[\s-]+at[\s-]+(?=(?:{_HANDLES})\b)", r"\1@", text, flags=re.I)
    text = re.sub(r"\s*@\s*", "@", text)
    # Join "skt . traders@" and "skt dot traders@", only in front of an @.
    text = re.sub(r"(?<=\w)(?:\s+\.\s*|[\s-]+dot[\s-]+)(?=\w+(?:(?:\s*\.|[\s-]+dot[\s-]+)\w+)*@)", ".", text, flags=re.I)
    text = re.sub(r"(?<=\d)-[a-z]{1,5}-(?=\d)", "", text, flags=re.I)
    text = re.sub(r"(?<=[\d(-])[Oo](?=\d)", "0", text)
    # Letters used as digits inside something that is otherwise a long number.
    return re.sub(r"\b[\dOoIl]{9,13}\b", lambda m: m.group(0).translate(str.maketrans("OoIl", "0011"))
                  if sum(c.isdigit() for c in m.group(0)) >= 7 else m.group(0), text)


def normalise(text: str) -> str:
    """Fold full-width forms, non-ASCII digits, invisible or stacked marks and (at)."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if c not in "\u200b\u2060\ufeff" and not "\u0300" <= c <= "\u036f")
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
    """Plain identifiers first, then disguised ones at lower confidence."""
    text = normalise(text)
    hits = _scan(text)
    seen = {(h.kind, h.value) for h in hits}
    hidden = undisguise(text)
    # Digits separated by symbols: accept only a run of exactly ten.
    first = "5-9" if config.TEST_NUMBERS else "6-9"
    loose = re.sub(rf"(?<![\d.,/*_-])([{first}](?:[\s./*_()-]{{0,3}}\d){{9}})(?![\s]?[./*_-]?\d)",
                   lambda m: digits(m.group(1)), hidden)
    for h in _scan(loose) if loose != text else []:
        if (h.kind, h.value) not in seen and h.kind in ("phone", "upi", "bank"):
            hits.append(Hit(h.kind, h.value, 0.6))
    return hits


SPLIT_HINT = re.compile(r"\b(number|phone|call|whatsapp|half|rest|balance|remaining|no|upi|meedhi)\b|எண்|மீதி", re.I)


def extract_split(earlier: list[str], text: str) -> list[Hit]:
    """Join a number or UPI ID that was sent in two consecutive messages."""
    if not earlier:
        return []
    a, b = (undisguise(normalise(t)).strip() for t in (earlier[-1], text))
    if re.fullmatch(r"@[a-z][a-z0-9]{1,30}\W*", b, re.I) and (m := re.search(r"[\w.-]{2,60}$", a)):
        return [Hit("upi", (m.group(0) + b).lower().rstrip(".,;!?"), 0.5)]
    if not (SPLIT_HINT.search(a) and SPLIT_HINT.search(b)) or re.search(r"(rs\.?|₹|bill|order)\s*\d", a + " " + b, re.I):
        return []
    pa, pb = (re.findall(r"\d(?:[\s-]?\d){2,8}", t) for t in (a, b))
    if len(pa) == len(pb) == 1:
        number = digits(pa[0] + pb[0])
        if len(number) == 10 and number[0] in ("56789" if config.TEST_NUMBERS else "6789"):
            return [Hit("phone", "+91" + number, 0.5)]
    return []


def _scan(text: str) -> list[Hit]:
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

    first = "5-9" if config.TEST_NUMBERS else "6-9"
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

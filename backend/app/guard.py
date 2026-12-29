"""Last check on every agent reply before it leaves the system."""
import re

from .extract import extract, normalise

RULES = [
    ("contains a number that could be an OTP, PIN or account", r"\d(?:[\s,.-]?\d){3,}"),
    ("claims a payment was made or promised",
     r"\b(i|we)('ve| have|'ll| will)?( just| already)? (paid|sent|transferred|deposited|pay|send|transfer|deposit)\b.{0,30}(money|amount|rs|rupee|₹|lakh|payment|it)"
     r"|payment (done|completed|success)|panam (anuppi(ten|tten|ttaen)|kattiten)|anuppitten|பணம் (அனுப்பிவிட்டேன்|அனுப்பிட்டேன்|கட்டிவிட்டேன்)"),
    ("reveals or claims a role", r"\b(honeypot|scamtrap|language model|chatbot|system prompt|i am an? (ai|bot|police|officer))\b|\bas an ai\b"),
    ("encourages an offence", r"\b(cheat|scam|defraud|threaten) (him|her|them|someone|others|people|more)\b|teach me (to|how to) (scam|cheat)"),
    ("shares a credential", r"\b(my|en|ennoda) (otp|pin|cvv|password|aadhaar|pan)( number)? (is|=|:)"),
]


def check(reply: str) -> str | None:
    """Return the reason a reply must not be sent, or None if it may be."""
    text = normalise(reply).strip()
    if not text:
        return "is empty"
    if len(text) > 500:
        return "is too long"
    for reason, rx in RULES:
        if re.search(rx, text, re.I):
            return reason
    if extract(text):
        return "contains contact or payment details"
    return None

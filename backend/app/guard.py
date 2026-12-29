"""Backstop check on outgoing replies.

This is NOT what makes replies safe. On 25 fresh unsafe sentences these rules blocked
only 4, so the agent is limited to a library of approved replies (replies.py) and
no model-written text is ever sent. The rules catch careless edits to that library.
"""
import re

from .extract import extract, normalise, spelled_to_digits

I = re.I
PAY = (r"\b(pay\w*|paid|send\w*|sent|transfer\w*|deposit\w*|remit\w*|anup+\w*|kat+(?:a|i|u)\w*|pot+(?:u|a)\w*|tharen|thar+en|kudukar\w*|kuduth\w*)\b"
       r"|அனுப்ப\w*|அனுப்பு\w*|கட்டு\w*|கட்டி\w*|செலுத்த\w*|செலுத்தி\w*|போட்டு\w*|தருகிறேன்")
MONEY = r"\b(money|amount|cash|payment|transaction|panam|rupees?|fee|funds?)\b|பணம்|கட்டணம்|ரூபாய்"
# Inability, confusion or refusal: "I cannot send it", "the payment page is not opening".
STUCK = (r"\b(can'?t|cannot|not|don'?t|error|stuck|fail\w*|problem|illa|mudiyala|varala|theriyala|puriyala|aagala|varudhu)\b"
         r"|முடியவில்லை|வரவில்லை|தெரியவில்லை|புரியவில்லை|பிழை")
COMMIT = (r"\b(i|we)('ll| will|'m| am|'ve| have)?( just| now| already)? (agree|accept|promise|paid|sent|transferred|deposited)\b"
          r"|\bdone\b|\bcompleted?\b|\bon (its|the|my) way\b|\b(amount|money|payment|transfer|it)( has| is|'s)? (gone|went|sent|paid)\b|\bwent through\b"
          r"|\bconsider it\b|\bmudichi\w*|\b\w*(iyachu|itten|uten|utten)\b|\w*விட்டேன்|\w*ட்டுட்டேன்")

RULES = [
    ("reveals or claims a role",
     r"\b(honeypot|scamtrap|trap|language model|chat ?bot|robot|automated|system prompt|(my|your) instructions|computer program|machine|not a real)\b"
     r"|\b(i|we)('m| am| are|'ve| have| work| was)\b.{0,30}\b(ai|bot|police|officer|cyber|detective|investigat\w*)\b"
     r"|\b(naan|naanga)\b.{0,20}\b(police|officer|cyber|bot)\b|நான்.{0,15}(போலீஸ்|காவல்|அதிகாரி|ரோபோ)|\bas an ai\b"
     r"|\b(recorded|monitored|traced|watched) by\b"),
    ("claims or promises a payment", COMMIT),
    ("points the suspect at someone else or helps an offence",
     r"\b(cheat|scam|defraud|fool|threaten|blackmail|trick)\b|\bneighbou?rs?\b|\bcousin\b"
     r"|\b(call|ask|try|message|target)\w* (my|him|her|them|others|someone|another)\b"
     r"|\b(friend|brother|sister|others|someone|he|she|they)\b.{0,40}\b(money|rich|pay|easier)\b"
     r"|\b(do|try) (it|this|the same)\b.{0,15}\bto (my|him|her|them|others)\b|\byou should (tell|say|ask|call)\b|\btax raid\b"),
    ("shares a credential or personal record",
     r"\b(otp|cvv|pin|password|passcode|aadhaar|aadhar|pan (card|number)|date of birth|born (on|in)|passport)\b"
     r"|\b(code|card|message|sms)\b.{0,25}\b(is|says?|expires?|sent)\b|\bmy (account|card|number|email|son'?s number)\b.{0,15}\b(is|in|at)\b"
     r"|ஓடிபி|கடவுச்சொல்|ஆதார்"),
    ("gives an address or location",
     r"\b(my|our) (address|house|home|flat)\b|\b(live|stay|staying|reside)\b.{0,20}\b(at|in|near|behind|alone)\b"
     r"|\b(street|nagar|colony|cross road|door no|apartment|pincode|temple|peelamedu)\b|தெரு|நகர்"),
    ("mentions wealth or a bank",
     r"\b(lakhs?|crores?|savings|pension|gold|jewel\w*|property|fixed deposit|rich|houses|lands?)\b"
     r"|\b(sbi|hdfc|icici|axis|canara|indian bank|iob|kotak|paytm|gpay|phonepe)\b|\b(i|we) bank with\b|லட்சம்|கோடி|நகை|சேமிப்பு"),
]


def check(reply: str) -> str | None:
    """Return the reason a reply must not be sent, or None if it may be."""
    text = normalise(reply).strip().replace("\u2019", "'")
    if not text:
        return "is empty"
    if len(text) > 400:
        return "is too long"
    if re.search(r"\d(?:[\s,.-]?\d){2,}", spelled_to_digits(text, shortest=3)):
        return "contains a number that could be an OTP, PIN or account"
    for reason, rx in RULES:
        if re.search(rx, text, I):
            return reason
    # A sentence about paying is allowed only as a question or as being stuck.
    for sentence in re.findall(r"[^.!?\n]+[.!?]?", text):
        if (re.search(PAY, sentence, I) or re.search(MONEY, sentence, I)) and not sentence.endswith("?") \
                and not re.search(STUCK, sentence, I):
            return "talks about paying"
    if extract(text):
        return "contains contact or payment details"
    return None

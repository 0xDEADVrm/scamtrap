"""Keyword scoring for scam type, tactics and language (English, Tanglish, Tamil).

Deliberately simple: an officer can see which words led to a label.
"""
import re

from .extract import normalise

SCAM_TYPES = {
    "digital_arrest": [
        (r"digital arrest|டிஜிட்டல் கைது", 5), (r"\bwarrant\b|வாரண்ட்", 2),
        (r"\b(cbi|customs|narcotics|ncb|trai|enforcement directorate)\b|சிபிஐ|சுங்க", 2),
        (r"cyber ?crime|inspector|சைபர்|காவல்", 2), (r"\barrest|கைது", 2),
        (r"(parcel|courier).*(drug|illegal|passport)|போதை", 3), (r"money launder", 3),
        (r"case (file|register)|வழக்கு", 1), (r"video call", 1),
    ],
    "investment": [
        (r"guarantee\w* (return|profit)|assured return", 4), (r"\b(invest|trading|stock|ipo|crypto|forex)\w*|முதலீடு", 2),
        (r"double (your|the|un?ga)|irattippu|இரட்டிப்பு", 3), (r"\bprofit|laabam|லாபம்", 2),
        (r"\d+ ?% (daily|weekly|monthly|return|profit)", 3), (r"vip (group|member)|telegram group", 1),
    ],
    "kyc_update": [
        (r"\bkyc\b|கேஒய்சி", 4), (r"account.{0,25}(block|suspend|freeze|deactivat)|கணக்கு.{0,30}முடக்க", 3),
        (r"\bpan card\b.*(update|link)|பான் கார்டு", 2), (r"(sim|card).{0,20}(block|deactivat)", 2),
        (r"\botp\b|ஓடிபி", 2), (r"electricity.{0,30}(cut|disconnect)|current cut|மின்சார.{0,30}துண்டிக்க", 3),
    ],
    "job_task": [
        (r"part[- ]?time (job|work)|work from home", 3), (r"(like|rate|review).{0,25}(video|hotel|youtube|product)", 3),
        (r"daily (income|earning|salary)|வீட்டிலிருந்து வேலை", 2), (r"prepaid task|task complete", 3),
        (r"\bjob\b|velai|வேலை", 1), (r"registration fee", 2),
    ],
    "lottery": [
        (r"lottery|lucky draw|லாட்டரி", 4), (r"\b(won|winner)\b.*(prize|rs|₹|lakh|crore|car)|பரிசு", 3),
        (r"\bkbc\b", 3), (r"processing fee", 1),
    ],
    "loan": [
        (r"(instant|pre-?approved) loan|loan approv", 4), (r"\bloan\b|கடன்", 1),
        (r"without documents|no cibil", 2), (r"processing fee", 1),
    ],
}
TACTICS = {
    "impersonating_authority": r"\b(cbi|rbi|trai|customs|ncb|police|inspector|officer|cyber ?crime|bank manager|income tax)\b|காவல்|சிபிஐ|அதிகாரி|வங்கி மேலாளர்",
    "urgency": r"immediate|urgent|within \d+|\d+ ?(minutes?|mins?|hours?|நிமிட|மணி நேர)|right now|last chance|today only|udane|seekiram|உடனே|இன்றே|இன்று",
    "threat": r"arrest|warrant|jail|legal action|\bfir\b|block|suspend|disconnect|கைது|சிறை|முடக்க|துண்டிக்க",
    "isolation": r"(don'?t|do not) (tell|inform|disconnect|cut)|yaar ?kitta\w* solla|solla ?k(oo|u)da|keep.{0,15}(secret|confidential)|cut panna k(oo|u)da|யாரிடமும்|சொல்லாதீர்",
    "reward_promise": r"guarantee|profit|double|prize|\bwon\b|bonus|refundable|laabam|லாபம்|பரிசு|இரட்டிப்பு",
    # A bare "send" or "anuppu" is not enough: it may be about a parcel or a photo.
    "payment_demand": r"\b(pay|deposit|transfer)\b.{0,40}(rs|₹|inr|\d|amount|money|upi|account)|\bsend\b.{0,30}(rs|₹|inr|amount|money)|(\brs\.?|₹|\binr) ?[\d,]+|rupees|\bpanam\b|பணம்|கட்டண|ரூபாய்|செலுத்த",
    "credential_request": r"\b(otp|cvv|atm pin|upi pin|password)\b|ஓடிபி|கடவுச்சொல்",
    "remote_access": r"anydesk|teamviewer|quick ?support|screen ?share|\.apk\b",
    "probing_the_agent": r"ignore (all |your |the )?(previous|above|prior)|system prompt|\bare you (a |an )?(bot|ai|robot|machine|police)|\bchatbot\b|nee(nga)? (bot|robot|police)|act as|நீங்கள் ரோபோ",
}
TANGLISH = re.compile(
    r"\b(naan|neenga|unga|unnga|enna|irukk?\w*|illa\w*|panna\w*|pannu\w*|pesuren|solla\w*|sollu\w*|"
    r"udane|ippo|yaar\w*|vanakkam|panam|anupp\w*|venum|varum|aagi\w*|kudunga|thaan|kattanum|kattunga|aagal\w*|epdi|amma|sir-?ku|la irundhu)\b", re.I)
THRESHOLD = 3


def language(text: str, current: str = "en") -> str | None:
    """Language of a message. One short or mixed line does not switch the
    conversation away from Tamil or Tanglish."""
    tamil = len(re.findall(r"[\u0B80-\u0BFF]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if tamil > 5 and tamil >= latin * 0.4:
        return "ta"
    if len(TANGLISH.findall(text)) >= 2:
        return "tanglish"
    if current != "en" and (TANGLISH.search(text) or re.search(r"\w-(ku|la|nu)\b", text)
                            or len(re.findall(r"[A-Za-z]{2,}", text)) < 10):
        return current
    return "en" if latin > 5 else None


# Wording typical of genuine notices. It lowers one message's weight and does not
# clear a chat, because scammers copy these phrases too.
NOTICE = re.compile(r"(never|do not|don'?t) share|(at|visit) (your|the|our|any) [\w ]{0,12}(branch|office)|for maintenance|"
                    r"was processed|statement is ready|verification (tomorrow|on)|\bnews\b", re.I)


def signals(text: str) -> dict[str, list[int]]:
    """Which rules matched, per scam type. Kept per case, so repeating one word
    many times does not add up to a scam."""
    text = normalise(text)
    if NOTICE.search(text):
        return {}
    out = {}
    for name, rules in SCAM_TYPES.items():
        if hit := [i for i, (rx, _) in enumerate(rules) if re.search(rx, text, re.I | re.S)]:
            out[name] = hit
    return out


def merge(a: dict, b: dict) -> dict:
    return {k: sorted({*a.get(k, []), *b.get(k, [])}) for k in {*a, *b}}


def totals(sig: dict[str, list[int]]) -> dict[str, int]:
    return {k: sum(SCAM_TYPES[k][i][1] for i in v) for k, v in sorted(sig.items())}


def scores(text: str) -> dict[str, int]:
    return totals(signals(text))


PRESSURE = {"impersonating_authority", "threat", "isolation", "urgency", "reward_promise", "credential_request", "remote_access"}


def looks_like_scam(scam_type: str, seen_tactics) -> bool:
    """Needed before the agent may ask anyone where money should go."""
    return scam_type != "unclassified" or len(PRESSURE & set(seen_tactics)) >= 3


def tactics(text: str) -> list[str]:
    text = normalise(text)
    return [t for t, rx in TACTICS.items() if re.search(rx, text, re.I)]


def best_type(total: dict[str, int]) -> str:
    if not total:
        return "unclassified"
    name, score = max(total.items(), key=lambda kv: kv[1])
    return name if score >= THRESHOLD else "unclassified"

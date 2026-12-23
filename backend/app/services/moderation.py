"""Rule-based chat checks. An AI check is added on top of these in Part 3."""
import re

BLOCKED_WORDS = {"idiot", "moron", "scum", "dumbass"}  # extend this list as needed
THREAT = re.compile(r"\b(kill|hurt|stab|shoot)\s+(you|u|him|her|them|yourself)\b")
LEET = str.maketrans("013@$", "oieas")  # catches id1ot, m0ron and similar


def clean(text: str) -> str:
    """Remove control and invisible characters and tidy spaces. Output is plain text, never HTML."""
    text = re.sub("[\x00-\x1f\x7f\u200b-\u200f\u2028-\u202e\ufeff]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def check(text: str) -> tuple[bool, str | None]:
    plain = text.lower().translate(LEET)
    words = re.findall(r"[a-z]+", plain)
    if any(word in BLOCKED_WORDS for word in words):
        return False, "abusive language"
    if THREAT.search(plain):
        return False, "threat"
    if re.search(r"https?://|www\.", plain):
        return False, "links are not allowed"
    if re.search(r"(.)\1{9,}", plain) or (len(words) >= 6 and len(set(words)) <= 2):
        return False, "spam"
    return True, None

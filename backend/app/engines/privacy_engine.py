import re

from collections import Counter
from dataclasses import dataclass


@dataclass(frozen=True)
class SensitiveMatch:

    category: str
    start: int
    end: int


PATTERNS = {

    "AADHAAR": re.compile(
        r"(?<!\w)[2-9]\d{3}[ -]?"
        r"\d{4}[ -]?\d{4}(?!\w)"
    ),

    "PAN": re.compile(
        r"\b[A-Z]{5}[0-9]{4}[A-Z]\b",
        re.IGNORECASE
    ),

    "PHONE": re.compile(
        r"(?<!\w)(?:\+91[ -]?)?"
        r"[6-9]\d{4}[ -]?\d{5}(?!\w)"
    ),

    "EMAIL": re.compile(
        r"\b[A-Za-z0-9._%+-]+@"
        r"[A-Za-z0-9.-]+\.[A-Za-z]{2,63}\b"
    ),

    "CARD": re.compile(
        r"(?<!\w)(?:\d[ -]?){12,18}\d(?!\w)"
    ),

    "CREDENTIAL": re.compile(
        r"""(?i)\b(?:api[_ -]?key|password|"""
        r"""passwd|secret[_ -]?key|access[_ -]?token)"""
        r"""\s*[:=]\s*(?P<value>"""
        r""""[^"\r\n]{1,512}"|"""
        r"""'[^'\r\n]{1,512}'|"""
        r"""[^\s,;]{1,512})"""
    ),

    "TOKEN": re.compile(
        r"(?i)\bBearer\s+"
        r"(?P<value>[A-Za-z0-9._~+/\-=]{8,})"
    )
}


RISK_WEIGHTS = {
    "EMAIL": 10,
    "PHONE": 15,
    "PAN": 35,
    "AADHAAR": 40,
    "CARD": 50,
    "CREDENTIAL": 60,
    "TOKEN": 60,
    "SENSITIVE": 60
}


def luhn_valid(value: str) -> bool:

    digits = re.sub(r"\D", "", value)

    if not 13 <= len(digits) <= 19:
        return False

    if len(set(digits)) == 1:
        return False

    total = 0

    for index, digit in enumerate(reversed(digits)):

        number = int(digit)

        if index % 2 == 1:

            number *= 2

            if number > 9:
                number -= 9

        total += number

    return total % 10 == 0


def detect_sensitive_data(
    text: str
) -> list[SensitiveMatch]:

    matches = []

    for category, pattern in PATTERNS.items():

        for match in pattern.finditer(text):

            if category == "CARD":

                if not luhn_valid(match.group()):
                    continue

            if category in {"CREDENTIAL", "TOKEN"}:

                start, end = match.span("value")

            else:

                start, end = match.span()

            matches.append(
                SensitiveMatch(
                    category=category,
                    start=start,
                    end=end
                )
            )

    return resolve_overlaps(matches)


def resolve_overlaps(
    matches: list[SensitiveMatch]
) -> list[SensitiveMatch]:

    if not matches:
        return []

    matches = sorted(
        matches,
        key=lambda item: (
            item.start,
            -item.end
        )
    )

    merged = [matches[0]]

    for current in matches[1:]:

        previous = merged[-1]

        if current.start < previous.end:

            if previous.category == current.category:

                category = previous.category

            elif (
                previous.category == "CARD"
                and current.category in {"AADHAAR", "PHONE"}
                and current.end <= previous.end
            ):

                category = "CARD"

            elif (
                current.category == "CARD"
                and previous.category in {"AADHAAR", "PHONE"}
                and current.start <= previous.start
                and current.end >= previous.end
            ):

                category = "CARD"

            else:

                category = "SENSITIVE"

            merged[-1] = SensitiveMatch(
                category=category,
                start=min(previous.start, current.start),
                end=max(previous.end, current.end)
            )

        else:

            merged.append(current)

    return merged


def calculate_risk(
    matches: list[SensitiveMatch]
) -> tuple[int, str]:

    score = min(
        100,
        sum(
            RISK_WEIGHTS.get(match.category, 10)
            for match in matches
        )
    )

    if score == 0:
        level = "none"

    elif score < 30:
        level = "low"

    elif score < 60:
        level = "medium"

    elif score < 90:
        level = "high"

    else:
        level = "critical"

    return score, level


def scan_text(text: str) -> dict:

    matches = detect_sensitive_data(text)

    redacted = text

    for match in reversed(matches):

        replacement = (
            f"[REDACTED_{match.category}]"
        )

        redacted = (
            redacted[:match.start]
            + replacement
            + redacted[match.end:]
        )

    counts = Counter(
        match.category for match in matches
    )

    risk_score, risk_level = calculate_risk(matches)

    return {
        "sensitive_data_detected": bool(matches),
        "total_detections": len(matches),
        "risk_score": risk_score,
        "risk_level": risk_level,
        "categories": dict(counts),
        "redacted_text": redacted,
        "detections": [
            {
                "category": match.category,
                "start": match.start,
                "end": match.end
            }
            for match in matches
        ]
    }


def sanitize_text(text: str) -> str:

    return scan_text(text)["redacted_text"]

def sanitize_messages(messages: list) -> tuple[list, dict]:

    sanitized_messages = []

    category_counts = Counter()

    total_detections = 0

    for message in messages:

        if not isinstance(message, dict):
            raise ValueError("Invalid message format.")

        role = message.get("role")

        content = message.get("content")

        if role not in {"system", "user", "assistant"}:
            raise ValueError("Unsupported message role.")

        if not isinstance(content, str):
            raise ValueError(
                "PrivacyGuard supports text messages only."
            )

        result = scan_text(content)

        sanitized_messages.append({
            "role": role,
            "content": result["redacted_text"]
        })

        total_detections += result["total_detections"]

        category_counts.update(
            result["categories"]
        )

    return sanitized_messages, {
        "enabled": True,
        "messages_scanned": len(messages),
        "total_detections": total_detections,
        "categories": dict(category_counts)
    }
"""Mobile numbers, stored in international form (+919876543210)."""

import re


def normalize_phone(text: str) -> str:
    """A bare 10-digit number is taken as Indian; other countries need a +code."""
    digits = re.sub(r"[\s().-]", "", text)
    if indian := re.fullmatch(r"(?:\+91|91|0)?([6-9][0-9]{9})", digits):
        return f"+91{indian[1]}"
    if re.fullmatch(r"\+(?!91)[1-9][0-9]{7,14}", digits):
        return digits
    raise ValueError("Enter a 10-digit Indian mobile number, or start with + and the country code.")

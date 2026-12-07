"""Check the AI's work date against simple relative phrases.

"Jumaat ni", "this Friday", "esok" and "lusa" have one correct answer for a
given reference date, so fixed code works it out instead of trusting the AI.
Anything vaguer ("minggu depan", "next Friday") is left to the AI.
"""

import re
from datetime import date, timedelta
from typing import Optional

_DAYS = {
    "isnin": 0, "monday": 0,
    "selasa": 1, "tuesday": 1,
    "rabu": 2, "wednesday": 2,
    "khamis": 3, "thursday": 3,
    "jumaat": 4, "jumat": 4, "friday": 4,
    "sabtu": 5, "saturday": 5,
    "ahad": 6, "sunday": 6,
}  # fmt: skip
_DAY = "|".join(_DAYS)
_THIS_DAY = re.compile(rf"\b(?:(?:hari\s+)?({_DAY})\s+(?:ni|ini)|this\s+({_DAY}))\b", re.I)
_OFFSET = re.compile(r"\b(esok|besok|tomorrow|lusa|hari\s+ni|hari\s+ini|today)\b", re.I)
_OFFSETS = {"esok": 1, "besok": 1, "tomorrow": 1, "lusa": 2}


def resolve(text: str, today: date) -> Optional[date]:
    """The single date the text clearly means, or None if unclear."""
    found = set()
    for match in _THIS_DAY.finditer(text):
        weekday = _DAYS[(match.group(1) or match.group(2)).lower()]
        found.add(today + timedelta(days=(weekday - today.weekday()) % 7))
    for match in _OFFSET.finditer(text):
        word = match.group(1).lower()
        found.add(today + timedelta(days=_OFFSETS.get(word, 0)))
    return found.pop() if len(found) == 1 else None

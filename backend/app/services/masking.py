"""Masking of sensitive data before text is stored or sent to the AI.

Order matters:
  1. Malaysian IC numbers are masked first — a 12-digit IC contains runs that
     look like a phone number (e.g. 9901*01-14-5678*), so phones must be
     protected only after ICs are gone.
  2. Phone numbers and ISO dates are then stashed behind sentinels so the
     bank pattern cannot swallow them (both are 8+ digit sequences).
  3. Remaining 8-17 digit sequences (optionally spaced/dashed) are treated
     as bank account numbers and masked.
  4. Sentinels are swapped back, so phone numbers and dates survive verbatim.
"""

import re

IC_SENTINEL = "[IC]"
BANK_SENTINEL = "[BANK]"
PHONE_SENTINEL = "[PHONE]"
EMAIL_SENTINEL = "[EMAIL]"

# 990101-14-5678, 99010114 5678, 990101145678 — 12 digits in 6-2-4 groups.
_IC = re.compile(r"\b\d{6}-?\d{2}-?\d{4}\b")

# 012-3456789, 012-345 6789, +60123456789, 60123456789, 0123456789
_PHONE = re.compile(r"(?:\+?6)?01\d(?:[-\s]?\d){6,9}\b")

# 2026-12-13 — 8 digits that are dates, not bank accounts.
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")

# 8-17 digits, possibly split into groups by spaces or dashes.
_BANK = re.compile(r"\b\d(?:[-\s]?\d){7,16}\b")


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def mask_contacts(text: str) -> str:
    """Hide phone numbers and email addresses from the AI provider.

    Applied only to text sent to the AI; what we store keeps them, so the
    worker can still see how to reach the hiring party.
    """
    if not text:
        return text
    text = _EMAIL.sub(EMAIL_SENTINEL, text)
    return _PHONE.sub(PHONE_SENTINEL, text)


def mask_sensitive(text: str) -> str:
    """Return text with IC and bank account numbers replaced by [IC] / [BANK].

    Phone numbers, money amounts, and dates are left untouched.
    """
    if not text:
        return text

    text = _IC.sub(IC_SENTINEL, text)

    # Protect phones and dates before looking for bank sequences.
    protected: dict[str, str] = {}

    def _stash(pattern: re.Pattern, marker: str) -> None:
        nonlocal text

        def _replace(match: re.Match) -> str:
            key = f"{marker}{len(protected)}{marker}"
            protected[key] = match.group(0)
            return key

        text = pattern.sub(_replace, text)

    _stash(_PHONE, "\x00")
    _stash(_DATE, "\x01")

    text = _BANK.sub(BANK_SENTINEL, text)

    for key, original in protected.items():
        text = text.replace(key, original)
    return text

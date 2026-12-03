"""Phone-number normalisation (WhatsApp ingest, FR-043 to FR-046).

Meta sends the sender as digits without '+' (e.g. 60123456789). Users may
enter '+60...', '60...' or a local '01...' form. Everything is normalised to
digits-only with the Malaysian country code: a leading '0' becomes '60'.
"""

import re

_NON_DIGITS = re.compile(r"[\s\-()+]")


def normalise_phone(raw: str) -> str:
    """Normalise to digits-only with the 60 country code.

    normalise_phone("+60 12-345 6789") -> "60123456789"
    normalise_phone("60123456789")     -> "60123456789"
    normalise_phone("0123456789")      -> "60123456789"
    """
    if not raw:
        return ""
    digits = _NON_DIGITS.sub("", raw)
    if digits.startswith("0"):
        return "60" + digits[1:]
    return digits


def mask_phone(raw: str) -> str:
    """For logs: keep only the last 4 digits visible."""
    digits = _NON_DIGITS.sub("", raw)
    if not digits:
        return ""
    return "*" * max(len(digits) - 4, 0) + digits[-4:]

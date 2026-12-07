"""Swap names and street addresses for stand-ins before text goes to the AI.

"Encik Faiz" is sent as "Encik PERSON_A" and "No 12 Jalan Mawar 3" as
"ADDRESS_A". The AI still sees who and where in the sentence, and the real
values are put back in its answer, so the worker sees nothing different.

Detection is rule-based and deliberately cautious, so some names (for
example a bare first name in lower case) are still sent. Town names such as
"Ipoh" are kept: they are needed and do not identify a person.
"""

import re
from typing import Optional

from app.schemas.job import JobFields

_HONORIFIC = (
    r"(?i:encik|en\.|puan|pn\.|cik|tuan|dato'?|datin|datuk|mr\.?|mrs\.?|ms\.?|miss|madam"
    r"|kak|akak|abang|abg|bang|bro|sis|uncle|auntie|aunty|boss)"
)
_WORD = r"[A-Z][a-zA-Z'’]+"
_NAME = rf"{_WORD}(?:\s+(?:bin|binti|bt|a/l|a/p)\s+{_WORD})?(?:\s+{_WORD})?"

_AFTER_HONORIFIC = re.compile(rf"\b{_HONORIFIC}\s+({_NAME})")
_AFTER_GREETING = re.compile(rf"(?i:\b(?:hi|hai|hello|helo|dear|salam)\b)[\s,]+({_WORD})")
_INTRODUCTION = re.compile(rf"(?i:\b(?:nama saya|my name is|i am|i'm|saya ialah)\b)\s+({_NAME})")
_SIGNATURE = re.compile(rf"(?:^|\s)[-–—~]\s*(?:{_HONORIFIC}\s+)?({_NAME})\s*$")
_ADDRESS = re.compile(
    r"(?:(?i:no\.?|lot|unit|blok|block)\s*\d+[A-Za-z]?(?:[-/]\d+[A-Za-z]?)*,?\s*)?"
    r"(?i:jalan|jln\.?|lorong|lrg\.?|persiaran|lebuh)\s+"
    r"[A-Z0-9][\w/-]*(?:\s+[A-Z0-9][\w/-]*){0,3}"
)
_TOKEN = re.compile(r"\b(PERSON|ADDRESS)_([A-Z]{1,2})\b")

# Capitalised words that follow a name but are not part of it.
_NOT_NAMES = {
    w.lower()
    for w in (
        "Isnin Selasa Rabu Khamis Jumaat Sabtu Ahad Monday Tuesday Wednesday Thursday "
        "Friday Saturday Sunday Januari Februari Mac April Mei Jun Julai Ogos September "
        "Oktober November Disember January February March May June July August October "
        "December Esok Lusa Hari Minggu Upah Gaji Bayaran Kerja Jaga Boleh Terima Kasih "
        "All Semua Everyone There Guys Team Admin RM Ok Okay Thanks Thank Boss Bos Bro Sis Kak "
        "Abang Bang Uncle Auntie Aunty Tuan Puan Encik Cik Dear Sir Madam"
    ).split()
}

_NAME_FIELDS = ("hiring_party", "worker_name")
_TEXT_FIELDS = (
    "job_title",
    "job_description",
    "hiring_party",
    "worker_name",
    "working_duration",
    "work_location",
    "responsibilities",
    "additional_terms",
    "benefits",
)
_HONORIFIC_PREFIX = re.compile(rf"^\s*{_HONORIFIC}\s+")
_PLAIN_NAME = re.compile(r"^[A-Za-z'’@./ -]{2,60}$")


def _letters(n: int) -> str:
    return chr(ord("A") + n) if n < 26 else chr(ord("A") + n // 26 - 1) + chr(ord("A") + n % 26)


def _trim(name: str) -> Optional[str]:
    """Drop trailing words that are not names; None if nothing is left."""
    words = name.split()
    while words and words[-1].lower() in _NOT_NAMES:
        words.pop()
    if not words or words[0].lower() in _NOT_NAMES:
        return None
    return " ".join(words)


class Pseudonymiser:
    """Remembers which stand-in belongs to which real value, for one AI call."""

    def __init__(self) -> None:
        self._real_to_token: dict[str, str] = {}
        self._token_to_real: dict[str, str] = {}
        self._counts = {"PERSON": 0, "ADDRESS": 0}

    def _add(self, kind: str, real: Optional[str]) -> None:
        real = (real or "").strip(" ,.")
        if len(real) < 2 or real in self._real_to_token or _TOKEN.fullmatch(real):
            return
        token = f"{kind}_{_letters(self._counts[kind])}"
        self._counts[kind] += 1
        self._real_to_token[real] = token
        self._token_to_real[token] = real

    def _find(self, text: str) -> None:
        for match in _ADDRESS.finditer(text):
            self._add("ADDRESS", match.group(0))
        for pattern in (_AFTER_HONORIFIC, _AFTER_GREETING, _INTRODUCTION, _SIGNATURE):
            for match in pattern.finditer(text):
                self._add("PERSON", _trim(match.group(1)))

    def _swap(self, text: str) -> str:
        # Longest first, so "Faiz Events" is not split by "Faiz".
        for real in sorted(self._real_to_token, key=len, reverse=True):
            text = re.sub(rf"(?<!\w){re.escape(real)}(?!\w)", self._real_to_token[real], text)
        return text

    def mask_text(self, text: str) -> str:
        if not text:
            return text
        self._find(text)
        return self._swap(text)

    def mask_fields(self, fields: JobFields) -> JobFields:
        """Mask names and addresses in an agreement's text fields."""
        for name in _NAME_FIELDS:
            value = getattr(fields, name)
            if value:
                plain = _HONORIFIC_PREFIX.sub("", value).strip()
                if _PLAIN_NAME.match(plain):
                    self._add("PERSON", plain)
        for name in _TEXT_FIELDS:
            value = getattr(fields, name)
            if value:
                self._find(value)
        updates = {
            name: self._swap(getattr(fields, name))
            for name in _TEXT_FIELDS
            if getattr(fields, name)
        }
        updates["source_quotes"] = {k: self._swap(v) for k, v in fields.source_quotes.items()}
        return fields.model_copy(update=updates)

    def restore(self, text: Optional[str]) -> Optional[str]:
        if not text or not self._token_to_real:
            return text
        return _TOKEN.sub(lambda m: self._token_to_real.get(m.group(0), m.group(0)), text)

    def restore_fields(self, fields: JobFields) -> JobFields:
        if not self._token_to_real:
            return fields
        updates = {name: self.restore(getattr(fields, name)) for name in _TEXT_FIELDS}
        updates["source_quotes"] = {k: self.restore(v) for k, v in fields.source_quotes.items()}
        return fields.model_copy(update=updates)

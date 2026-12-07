"""Our own job-detail extractor: fixed rules, no AI, runs on our server.

Builds on simple_fields.py (pay, hours, dates, payment method) and adds the
job title, work location, hiring party and worker name. It is a rule-based
reader, not a trained model, and only covers common ways of writing these.

Used to fill details the AI left blank, to give a fuller result when the AI
is unavailable, and (only if OWN_EXTRACTOR_FIRST is switched on) to skip the
AI when it finds everything that matters. Measured by
scripts/evaluate_own_extractor.py.
"""

import re
from datetime import date
from typing import Optional

from app.services import simple_fields
from app.services.pseudonymise import _HONORIFIC, _NAME, _NOT_NAMES, _trim

# Common short-job wording -> the phrase is taken verbatim from the message.
_JOBS = re.compile(
    r"\b(?:"
    r"jaga\s+(?:booth|kaunter|counter|gerai|kedai|stall|anak|parking|pintu)"
    r"|(?:event|wedding|kenduri)\s+crew|crew|promoter|usher|waiter|waitress|barista|cashier"
    r"|juruwang|rider|despatch|dispatch|driver|pemandu|tutor|tuition|photographer|jurugambar"
    r"|videographer|cleaner|cuci\s+(?:rumah|pinggan|kereta)|packing|pembantu\s+kedai|pembantu"
    r"|helper|designer|translator|translate|MC|emcee|babysit(?:ter)?|dog\s+walking|gardener"
    r"|security|guard|angkat\s+barang|delivery\s+helper|receptionist|data\s+entry"
    r"|admin\s+assistant|video\s+editing"
    r")\b",
    re.I,
)
_PLACE = re.compile(
    r"\b(?i:kat|di|dekat|dkt|at|in|@|lokasi:?|venue:?)\s+"
    r"((?:[A-Z][\w'&-]*|KL|PJ|JB)"
    r"(?:\s+(?:[A-Z][\w'&-]*|\d+(?![\d:.]|\s*(?:am|pm|pagi|petang|ptg|malam|pg)\b|\s*-)))*)"
)
_SIGNATURE = re.compile(rf"(?:^|\s)[-–—~]\s*((?:{_HONORIFIC}\s+)?({_NAME}))\s*$")
_GREETING = re.compile(r"(?i:\b(?:hi|hai|hello|helo|dear|salam)\b)[\s,]+([A-Z][a-zA-Z'’]+)")
_PLACE_STOP = {w.lower() for w in ("Sabtu Ahad Isnin Selasa Rabu Khamis Jumaat RM".split())}


def _place(text: str) -> Optional[str]:
    for match in _PLACE.finditer(text):
        words = []
        for word in match.group(1).split():
            if word.lower() in _PLACE_STOP or word.lower() in _NOT_NAMES:
                break
            words.append(word)
        if words:
            return " ".join(words)
    return None


def read(text: str, today: Optional[date] = None) -> dict:
    """JobFields values our rules can read from the text (never guessed)."""
    values = simple_fields.read(text, today)
    quotes = values.setdefault("source_quotes", {})

    job = _JOBS.search(text)
    if job:
        values["job_title"] = job.group(0)[0].upper() + job.group(0)[1:]
        quotes["job_title"] = job.group(0)
    place = _place(text)
    if place:
        values["work_location"] = place
        quotes["work_location"] = place
    signed = _SIGNATURE.search(text)
    if signed and _trim(signed.group(2)):
        values["hiring_party"] = signed.group(1).strip()
        quotes["hiring_party"] = signed.group(0).strip()
    greeted = _GREETING.search(text)
    if greeted and _trim(greeted.group(1)):
        values["worker_name"] = greeted.group(1)
        quotes["worker_name"] = greeted.group(0)
    if not quotes:
        values.pop("source_quotes")
    return values


# What a result needs before the AI can be skipped (OWN_EXTRACTOR_FIRST).
ENOUGH_TO_SKIP_AI = ("job_title", "work_location", "payment_amount")


def is_complete(values: dict) -> bool:
    return all(values.get(name) for name in ENOUGH_TO_SKIP_AI) and bool(
        values.get("work_date") or values.get("start_time")
    )

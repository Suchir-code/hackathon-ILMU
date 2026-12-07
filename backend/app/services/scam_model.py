"""Our own scam-message classifier: a small multinomial Naive Bayes.

Written from scratch (no external model, service or library). It runs inside
the backend, so no message leaves the server for this check.

PROTOTYPE: trained on a small set of synthetic examples (scam_data.py), so it
is a second opinion beside the rules in risk.py, never proof either way.
"""

import math
import re
from collections import Counter
from functools import lru_cache

from app.services.scam_data import LEGIT, SCAM

# Only speak up when fairly sure, to avoid alarming workers over normal jobs.
THRESHOLD = 0.9
# Very short messages carry too little signal to judge.
MIN_KNOWN_WORDS = 4

_WORD = re.compile(r"[a-z]+|\d+")


def _tokens(text: str) -> list[str]:
    """Lower-cased words and word pairs; amounts are grouped by size."""
    words = []
    for word in _WORD.findall(text.lower()):
        if word.isdigit():
            word = "<small>" if int(word) < 300 else "<large>"
        words.append(word)
    return words + [f"{a} {b}" for a, b in zip(words, words[1:], strict=False)]


@lru_cache
def _train() -> tuple[Counter, Counter, int]:
    scam = Counter(t for text in SCAM for t in _tokens(text))
    legit = Counter(t for text in LEGIT for t in _tokens(text))
    return scam, legit, len(set(scam) | set(legit))


def _weights(text: str) -> dict[str, float]:
    """Log-odds of each known token (positive points towards a scam)."""
    scam, legit, vocabulary = _train()
    scam_total = sum(scam.values()) + vocabulary
    legit_total = sum(legit.values()) + vocabulary
    return {
        t: math.log((scam[t] + 1) / scam_total) - math.log((legit[t] + 1) / legit_total)
        for t in set(_tokens(text))
        if t in scam or t in legit
    }


def scam_probability(text: str) -> float:
    """0.0 to 1.0. Returns 0.0 when there is too little to judge."""
    weights = _weights(text)
    if sum(1 for t in weights if " " not in t) < MIN_KNOWN_WORDS:
        return 0.0
    # Both classes get an equal prior. Clamp so exp() cannot overflow.
    score = max(-30.0, min(30.0, sum(weights.values())))
    return 1 / (1 + math.exp(-score))


def strongest_words(text: str, limit: int = 3) -> list[str]:
    """The words that pushed the message furthest towards 'scam'."""
    weights = _weights(text)
    words = [t for t, w in weights.items() if w > 0 and " " not in t and t[0] != "<"]
    return sorted(words, key=lambda t: (-weights[t], t))[:limit]

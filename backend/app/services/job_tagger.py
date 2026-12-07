"""Our own trained job-detail tagger: an averaged perceptron, written from scratch.

It labels each word of a message as part of a job title (JOB), a work place
(LOC), a hiring business (ORG) or none, using the word itself and the words
around it, so it can recognise titles and places it never saw (for example
"Perlukan segera juruteknik di Kuantan"). Trained in about a second on the
synthetic examples in job_tagger_data.py when first used; runs on our server,
so no text leaves it for this step.

PROTOTYPE: synthetic training data only. It is used last, after our rules and
ILMU, and only to fill a blank, and only when it is confident (MIN_MARGIN).
Measured by scripts/evaluate_job_tagger.py.
"""

import random
import re
from collections import defaultdict
from functools import lru_cache
from typing import Optional

from app.services.job_tagger_data import training_set

TAGS = ["O", "B-JOB", "I-JOB", "B-LOC", "I-LOC", "B-ORG", "I-ORG"]
FIELDS = {"JOB": "job_title", "LOC": "work_location", "ORG": "hiring_party"}
EPOCHS = 8
# How far the chosen label must beat the next best for every word of a span.
MIN_MARGIN = 5.0

_TOKEN = re.compile(r"\w+(?:[-'’.]\w+)*|[^\w\s]")


def tokenise(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(0), m.start(), m.end()) for m in _TOKEN.finditer(text)]


def _shape(word: str) -> str:
    word = re.sub(r"\d+", "d", word)
    return re.sub(r"[a-z]+", "x", re.sub(r"[A-Z]+", "X", word))


def _features(words: list[str], i: int, prev: str, prev2: str) -> list[str]:
    def low(j: int) -> str:
        return words[j].lower() if 0 <= j < len(words) else ("<s>" if j < 0 else "</s>")

    w = low(i)
    feats = [
        "bias",
        "w=" + w,
        "suf3=" + w[-3:],
        "pre3=" + w[:3],
        "shape=" + _shape(words[i]),
        "p1=" + prev,
        "p1p2=" + prev + "|" + prev2,
        "w-1=" + low(i - 1),
        "w-2=" + low(i - 2),
        "w+1=" + low(i + 1),
        "w+2=" + low(i + 2),
        "w-1|p1=" + low(i - 1) + "|" + prev,
        "w-1|w=" + low(i - 1) + "|" + w,
        "w|w+1=" + w + "|" + low(i + 1),
    ]
    if words[i][:1].isupper():
        feats.append("cap")
        if i > 0 and words[i - 1][:1].isupper():
            feats.append("cap-after-cap")
    return feats


def _allowed(tag: str, prev: str) -> bool:
    """I-X may only continue a B-X or I-X."""
    return not tag.startswith("I-") or prev[2:] == tag[2:]


class Perceptron:
    def __init__(self) -> None:
        self.weights: dict = defaultdict(lambda: defaultdict(float))
        self._totals: dict = defaultdict(float)
        self._stamps: dict = defaultdict(int)
        self._step = 0

    def scores(self, feats: list[str]) -> dict:
        totals = dict.fromkeys(TAGS, 0.0)
        for f in feats:
            for tag, weight in self.weights.get(f, {}).items():
                totals[tag] += weight
        return totals

    def _update(self, truth: str, guess: str, feats: list[str]) -> None:
        self._step += 1
        if truth == guess:
            return
        for f in feats:
            for tag, delta in ((truth, 1.0), (guess, -1.0)):
                key = (f, tag)
                self._totals[key] += (self._step - self._stamps[key]) * self.weights[f][tag]
                self._stamps[key] = self._step
                self.weights[f][tag] += delta

    def _average(self) -> None:
        for f, tags in self.weights.items():
            for tag, weight in tags.items():
                key = (f, tag)
                total = self._totals[key] + (self._step - self._stamps[key]) * weight
                tags[tag] = total / max(self._step, 1)

    def tag(self, words: list[str]) -> list[tuple[str, float]]:
        """Greedy left-to-right: (tag, margin over the next best) per word."""
        out: list[tuple[str, float]] = []
        prev, prev2 = "<s>", "<s>"
        for i in range(len(words)):
            scores = self.scores(_features(words, i, prev, prev2))
            ranked = sorted(
                (t for t in TAGS if _allowed(t, prev)), key=lambda t: scores[t], reverse=True
            )
            best = ranked[0]
            margin = scores[best] - scores[ranked[1]] if len(ranked) > 1 else 99.0
            out.append((best, margin))
            prev, prev2 = best, prev
        return out

    def train(self, examples: list, epochs: int = EPOCHS, seed: int = 7) -> "Perceptron":
        examples = list(examples)
        rng = random.Random(seed)
        for _ in range(epochs):
            rng.shuffle(examples)
            for pairs in examples:
                words = [w for w, _ in pairs]
                prev, prev2 = "<s>", "<s>"
                for i, (_, truth) in enumerate(pairs):
                    feats = _features(words, i, prev, prev2)
                    scores = self.scores(feats)
                    guess = max((t for t in TAGS if _allowed(t, prev)), key=lambda t: scores[t])
                    self._update(truth, guess, feats)
                    prev, prev2 = guess, prev
        self._average()
        return self


@lru_cache(maxsize=1)
def model() -> Perceptron:
    return Perceptron().train(training_set())


def spans(text: str, tagger: Optional[Perceptron] = None) -> list[tuple[str, str, float]]:
    """(label, verbatim text, weakest margin) for each tagged span."""
    tokens = tokenise(text)
    tagged = (tagger or model()).tag([t for t, _, _ in tokens])
    found: list[tuple[str, str, float]] = []
    start = end = None
    label, margin = "", 0.0
    for (_, s, e), (tag, m) in zip(tokens, tagged, strict=True):
        if tag.startswith("I-") and start is not None:
            end, margin = e, min(margin, m)
            continue
        if start is not None:
            found.append((label, text[start:end], margin))
            start = None
        if tag.startswith("B-"):
            start, end, label, margin = s, e, tag[2:], m
    if start is not None:
        found.append((label, text[start:end], margin))
    return found


def read(text: str, tagger: Optional[Perceptron] = None) -> dict:
    """The first confident span per field: {"job_title": ..., ...}."""
    values: dict = {}
    for label, phrase, margin in spans(text, tagger):
        field = FIELDS[label]
        if margin >= MIN_MARGIN and field not in values:
            values[field] = phrase
    return values

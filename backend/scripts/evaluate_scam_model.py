"""Measure the scam model by leave-one-out: each example is judged by a model
trained on all the others.

Run from backend/:  python -m scripts.evaluate_scam_model
"""

from app.services.scam_data import LEGIT, SCAM
from app.services.scam_model import THRESHOLD, scam_probability, train


def evaluate() -> tuple[int, int]:
    """Return (scams caught, normal jobs wrongly flagged)."""
    caught = sum(
        scam_probability(text, train(SCAM[:i] + SCAM[i + 1 :], LEGIT)) >= THRESHOLD
        for i, text in enumerate(SCAM)
    )
    false_alarms = sum(
        scam_probability(text, train(SCAM, LEGIT[:i] + LEGIT[i + 1 :])) >= THRESHOLD
        for i, text in enumerate(LEGIT)
    )
    return caught, false_alarms


if __name__ == "__main__":
    caught, false_alarms = evaluate()
    print(f"scams caught: {caught}/{len(SCAM)}")
    print(f"normal jobs wrongly flagged: {false_alarms}/{len(LEGIT)}")

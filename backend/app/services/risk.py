"""Risk assessment: fixed rules first, then our own small model (no external AI).

Each rule scans the (already masked) text for scam warning signs. A hit
produces one RiskIndicator: what fired, why it matters, and the masked
evidence snippet. Multiple hits produce multiple indicators; no hits means
no_warning_signs_identified. Only when no rule fires does the prototype
classifier in scam_model.py give a second opinion.
"""

import re

from app.schemas.job import AssessmentStatus, RiskAssessment, RiskIndicator
from app.services import scam_model

# (type, explanation, patterns) — patterns are case-insensitive.
RULES: list[tuple[str, str, list[re.Pattern]]] = [
    (
        "upfront_payment_request",
        "The hiring party asks the worker to pay money (a deposit, registration fee, "
        "or similar) before starting work.",
        [
            re.compile(
                r"\b(?:deposit|fee|yuran(?:\s+pendaftaran)?|bayaran\s+pendaftaran)\b", re.IGNORECASE
            ),  # noqa: E501
            re.compile(
                r"\b(?:pay|bayar|hantar|transfer)\s+(?:the\s+)?(?:deposit|fee|yuran)", re.IGNORECASE
            ),  # noqa: E501
        ],
    ),
    (
        "otp_or_bank_login_request",
        "The message asks for an OTP, TAC code, or online banking login — real "
        "employers never need these.",
        [
            re.compile(r"\b(?:otp|tac|m-tac|tac\s+code|verification\s+code)\b", re.IGNORECASE),
            re.compile(
                r"\b(?:bank\s+login|log\s*in\s+(?:to\s+)?(?:your\s+)?bank|username\s+dan\s+password)\b",
                re.IGNORECASE,
            ),  # noqa: E501
        ],
    ),
    (
        "suspicious_link",
        "The message contains a shortened or redirect link that hides its destination.",
        [
            re.compile(
                r"\b(?:bit\.ly|tinyurl\.com|t\.co|goo\.gl|is\.gd|cutt\.ly|rb\.gy|shorturl\.at)/\w+",
                re.IGNORECASE,
            ),  # noqa: E501
            re.compile(r"\b(?:wa\.me|linktr\.ee)/\w+", re.IGNORECASE),
        ],
    ),
    (
        "unrealistic_pay",
        "The offered pay is implausibly high for the work described — a common bait in job scams.",
        [
            re.compile(r"\brm\s?5[0-9]{3,}\b", re.IGNORECASE),  # RM5,000+/day style
            re.compile(r"\b(?:sehari|per\s?day|a\s?day)\b.*\brm\s?\d{4,}\b", re.IGNORECASE),
            re.compile(r"\brm\s?\d{4,}\b.*\b(?:sehari|per\s?day|a\s?day)\b", re.IGNORECASE),
        ],
    ),
    (
        "ic_photo_request",
        "The message asks for a photo of the worker's IC — a classic identity-theft step.",
        [
            re.compile(r"\b(?:ic\s+card|kad\s+pengenalan|mykad|mykad\s+photo)\b", re.IGNORECASE),
            re.compile(
                r"\b(?:hantar|send|submit|snap|ambil)\b.*\b(?:ic|kad)\b.*\b(?:gambar|photo|salinan|copy)\b",
                re.IGNORECASE,
            ),  # noqa: E501
            re.compile(
                r"\b(?:gambar|photo|salinan|copy)\b.*\b(?:ic|kad\s+pengenalan)\b", re.IGNORECASE
            ),  # noqa: E501
        ],
    ),
]

# Context: uppercase, lowercase, or part of a longer line around the match.
SNIPPET_CONTEXT = 40


def _snippet(text: str, start: int, end: int) -> str:
    """Return the matched text plus a little context, trimmed to word bounds."""
    ctx_start = max(0, start - SNIPPET_CONTEXT)
    ctx_end = min(len(text), end + SNIPPET_CONTEXT)
    snippet = text[ctx_start:ctx_end].strip()
    # Trim half-words at the edges for readability.
    if ctx_start > 0 and " " in snippet:
        snippet = snippet.split(" ", 1)[1]
    if ctx_end < len(text) and " " in snippet:
        snippet = snippet.rsplit(" ", 1)[0]
    return snippet


def assess_risk(masked_text: str) -> RiskAssessment:
    """Run every rule over the masked text and collect one indicator per hit."""
    indicators: list[RiskIndicator] = []
    for rule_type, explanation, patterns in RULES:
        for pattern in patterns:
            match = pattern.search(masked_text)
            if match:
                indicators.append(
                    RiskIndicator(
                        type=rule_type,
                        explanation=explanation,
                        evidence=_snippet(masked_text, match.start(), match.end()),
                    )
                )
                break  # one indicator per rule, first match wins
    if not indicators and scam_model.scam_probability(masked_text) >= scam_model.THRESHOLD:
        words = ", ".join(scam_model.strongest_words(masked_text))
        indicators.append(
            RiskIndicator(
                type="possible_scam_pattern",
                explanation=(
                    "The wording resembles common job scams. This is an automated estimate "
                    "from our own model and can be wrong; check who is hiring before agreeing."
                ),
                evidence=f"Words that stood out: {words}",
            )
        )
    status = (
        AssessmentStatus.warning_signs_detected
        if indicators
        else AssessmentStatus.no_warning_signs_identified
    )
    return RiskAssessment(assessment_status=status, indicators=indicators)

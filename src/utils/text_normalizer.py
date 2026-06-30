"""
src/utils/text_normalizer.py
-----------------------------
Normalizes raw speech-to-text output and fuzzy-matches it against the
configured YES / NO vocabularies. Handles casing, punctuation, filler
words, and partial / misspelled matches using rapidfuzz.
"""
from __future__ import annotations

import re
from typing import Tuple

from rapidfuzz import fuzz

from config import settings
from src.models.schemas import AnswerType

_FILLER_WORDS = {
    "um", "uh", "like", "well", "so", "you", "know", "i", "think",
    "kind", "of", "a", "the", "is", "it", "uhh", "umm", "okay", "ok",
    "please", "actually",
}

_PUNCT_RE = re.compile(r"[^\w\s']")


def normalize(text: str) -> str:
    """Lowercase, strip punctuation, and remove filler words."""
    text = text.lower().strip()
    text = _PUNCT_RE.sub("", text)
    tokens = [t for t in text.split() if t not in _FILLER_WORDS]
    cleaned = " ".join(tokens).strip()
    return cleaned if cleaned else text  # fall back to raw if everything got stripped


def classify_answer(raw_text: str, threshold: int | None = None) -> Tuple[AnswerType, float]:
    """
    Classify a raw transcribed utterance as YES / NO / UNKNOWN / EMPTY.

    Uses exact substring checks first (fast path), then falls back to
    rapidfuzz token-set matching against the configured vocabularies.

    Returns:
        (AnswerType, confidence_score 0-100)
    """
    if not raw_text or not raw_text.strip():
        return AnswerType.EMPTY, 0.0

    cleaned = normalize(raw_text)
    threshold = threshold if threshold is not None else settings.FUZZY_MATCH_THRESHOLD

    # Fast path: exact / substring containment.
    for word in settings.NO_WORDS:
        if word in cleaned:
            return AnswerType.NO, 100.0
    for word in settings.YES_WORDS:
        if word in cleaned:
            return AnswerType.YES, 100.0

    # Fuzzy path: best score across both vocabularies.
    best_yes = max((fuzz.token_set_ratio(cleaned, w) for w in settings.YES_WORDS), default=0)
    best_no = max((fuzz.token_set_ratio(cleaned, w) for w in settings.NO_WORDS), default=0)

    if best_yes >= threshold and best_yes >= best_no:
        return AnswerType.YES, float(best_yes)
    if best_no >= threshold and best_no > best_yes:
        return AnswerType.NO, float(best_no)

    return AnswerType.UNKNOWN, float(max(best_yes, best_no))

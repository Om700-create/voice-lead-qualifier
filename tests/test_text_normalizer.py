"""
tests/test_text_normalizer.py
-------------------------------
Tests for fuzzy yes/no classification.
"""
from src.models.schemas import AnswerType
from src.utils.text_normalizer import classify_answer


def test_exact_yes():
    result, conf = classify_answer("Yes")
    assert result == AnswerType.YES
    assert conf == 100.0


def test_exact_no():
    result, conf = classify_answer("No")
    assert result == AnswerType.NO
    assert conf == 100.0


def test_yes_with_filler_words():
    result, _ = classify_answer("um yeah i think so")
    assert result == AnswerType.YES


def test_no_with_punctuation():
    result, _ = classify_answer("Nope!!")
    assert result == AnswerType.NO


def test_phrase_not_really():
    result, _ = classify_answer("not really")
    assert result == AnswerType.NO


def test_phrase_of_course():
    result, _ = classify_answer("Of course!")
    assert result == AnswerType.YES


def test_empty_string():
    result, conf = classify_answer("")
    assert result == AnswerType.EMPTY
    assert conf == 0.0


def test_whitespace_only():
    result, _ = classify_answer("   ")
    assert result == AnswerType.EMPTY


def test_gibberish_is_unknown():
    result, _ = classify_answer("purple elephants dancing")
    assert result == AnswerType.UNKNOWN


def test_misspelled_yes_fuzzy_match():
    # slight mis-transcription should still fuzzy-match to YES
    result, _ = classify_answer("yess")
    assert result == AnswerType.YES


def test_case_insensitivity():
    result, _ = classify_answer("ABSOLUTELY")
    assert result == AnswerType.YES

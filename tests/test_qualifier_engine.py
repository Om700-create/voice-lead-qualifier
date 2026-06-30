"""
tests/test_qualifier_engine.py
--------------------------------
Tests for the core LeadQualifierEngine state machine, covering the
full happy path (hot lead), each rejection branch, invalid/unclear
answers, and conversation reset.
"""
import pytest

from src.logic.qualifier import LeadQualifierEngine
from src.models.schemas import LeadStatus


def test_full_yes_path_results_in_hot_lead():
    engine = LeadQualifierEngine()

    assert engine.current_question().key.value == "home_ownership"
    r1 = engine.submit_answer("yes")
    assert not r1.is_terminal
    assert r1.next_question.key.value == "budget"

    r2 = engine.submit_answer("yeah definitely")
    assert not r2.is_terminal
    assert r2.next_question.key.value == "timeline"

    r3 = engine.submit_answer("absolutely")
    assert r3.is_terminal
    assert r3.status == LeadStatus.HOT_LEAD
    assert engine.session.conversation.status == LeadStatus.HOT_LEAD
    assert engine.session.lead_score == 3
    assert engine.is_complete()


def test_no_on_first_question_rejects_immediately():
    engine = LeadQualifierEngine()
    result = engine.submit_answer("no")
    assert result.is_terminal
    assert result.status == LeadStatus.NOT_QUALIFIED
    assert engine.session.conversation.status == LeadStatus.NOT_QUALIFIED
    assert "do not qualify" in result.message.lower()


def test_no_on_second_question_rejects():
    engine = LeadQualifierEngine()
    engine.submit_answer("yes")  # home ownership -> pass
    result = engine.submit_answer("nope")  # budget -> fail
    assert result.is_terminal
    assert result.status == LeadStatus.NOT_QUALIFIED


def test_no_on_third_question_rejects():
    engine = LeadQualifierEngine()
    engine.submit_answer("yes")
    engine.submit_answer("sure")
    result = engine.submit_answer("not really")
    assert result.is_terminal
    assert result.status == LeadStatus.NOT_QUALIFIED


def test_unknown_answer_does_not_advance_and_asks_again():
    engine = LeadQualifierEngine()
    before = engine.current_question()
    result = engine.submit_answer("purple elephants")
    assert not result.is_terminal
    assert result.needs_clarification is True
    assert engine.current_question() == before  # question did not advance


def test_empty_answer_requests_clarification():
    engine = LeadQualifierEngine()
    result = engine.submit_answer("")
    assert result.needs_clarification is True
    assert not result.is_terminal


def test_submit_answer_after_completion_raises():
    engine = LeadQualifierEngine()
    engine.submit_answer("yes")
    engine.submit_answer("yes")
    engine.submit_answer("yes")
    assert engine.is_complete()
    with pytest.raises(RuntimeError):
        engine.submit_answer("yes")


def test_reset_restores_fresh_session():
    engine = LeadQualifierEngine()
    old_session_id = engine.session.session_id
    engine.submit_answer("no")
    assert engine.is_complete()

    engine.reset()
    assert not engine.is_complete()
    assert engine.session.session_id != old_session_id
    assert engine.current_question().key.value == "home_ownership"
    assert len(engine.session.conversation.turns) == 0


def test_conversation_records_all_turns():
    engine = LeadQualifierEngine()
    engine.submit_answer("yes")
    engine.submit_answer("yes")
    engine.submit_answer("yes")
    assert len(engine.session.conversation.turns) == 3
    for turn in engine.session.conversation.turns:
        assert turn.answer is not None

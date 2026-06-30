"""
src/logic/qualifier.py
-----------------------
The core business-logic state machine that drives the lead qualification
conversation. Pure Python, no I/O — fully unit-testable in isolation
from speech/UI layers (Clean Architecture: logic layer knows nothing
about Streamlit, Whisper, or TTS).
"""
from __future__ import annotations

from typing import List, Optional

from config import settings
from src.models.schemas import (
    Answer,
    AnswerType,
    Conversation,
    ConversationTurn,
    LeadStatus,
    Question,
    QuestionKey,
    Session,
)
from src.utils.logger import get_logger
from src.utils.text_normalizer import classify_answer

logger = get_logger()


def build_question_set() -> List[Question]:
    """Builds the ordered list of qualification questions."""
    return [
        Question(
            key=QuestionKey.HOME_OWNERSHIP,
            order=1,
            text="Do you own your home?",
        ),
        Question(
            key=QuestionKey.BUDGET,
            order=2,
            text=f"Is your renovation budget over ${settings.BUDGET_THRESHOLD_USD:,}?",
        ),
        Question(
            key=QuestionKey.TIMELINE,
            order=3,
            text=f"Are you planning to start within the next {settings.TIMELINE_MONTHS} months?",
        ),
    ]


GREETING_TEXT = (
    "Hi! Thanks for calling about your home renovation project. "
    "I just have a few quick questions to see how we can help."
)

HOT_LEAD_TEXT = (
    "Congratulations! You qualify as a Hot Lead. "
    "Normally I would transfer your call to a renovation specialist."
)


class LeadQualifierEngine:
    """
    Drives a single qualification session, one question at a time.

    Usage:
        engine = LeadQualifierEngine()
        question = engine.current_question()
        ...
        result = engine.submit_answer(raw_text)
        if result.is_terminal:
            ...
    """

    def __init__(self, session: Optional[Session] = None) -> None:
        self.session: Session = session or Session()
        self.questions: List[Question] = build_question_set()
        self._index: int = 0
        logger.info("New qualification session started: {}", self.session.session_id)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def is_complete(self) -> bool:
        return self.session.conversation.status != LeadStatus.IN_PROGRESS

    def current_question(self) -> Optional[Question]:
        if self._index >= len(self.questions):
            return None
        return self.questions[self._index]

    def submit_answer(self, raw_text: str) -> "StepResult":
        """
        Process a raw (transcribed) answer for the current question,
        advance the state machine, and return a StepResult describing
        what happened.
        """
        question = self.current_question()
        if question is None:
            raise RuntimeError("submit_answer() called after conversation already complete.")

        answer_type, confidence = classify_answer(raw_text)
        answer = Answer(raw_text=raw_text, parsed=answer_type, confidence=confidence)

        turn = ConversationTurn(question=question, answer=answer)
        self.session.conversation.add_turn(turn)

        logger.info(
            "Q[{}] '{}' -> answer='{}' parsed={} confidence={:.1f}",
            question.order, question.text, raw_text, answer_type.value, confidence,
        )

        if answer_type == AnswerType.NO:
            self._reject(question)
            return StepResult(
                is_terminal=True,
                status=LeadStatus.NOT_QUALIFIED,
                message=question.rejection_message,
                next_question=None,
            )

        if answer_type in (AnswerType.UNKNOWN, AnswerType.EMPTY):
            # Don't advance — ask the same question again with a clarifying nudge.
            return StepResult(
                is_terminal=False,
                status=LeadStatus.IN_PROGRESS,
                message="Sorry, I didn't quite catch that — could you say yes or no?",
                next_question=question,
                needs_clarification=True,
            )

        # YES -> advance.
        self.session.lead_score += 1
        self._index += 1
        next_q = self.current_question()

        if next_q is None:
            self._qualify_hot_lead()
            return StepResult(
                is_terminal=True,
                status=LeadStatus.HOT_LEAD,
                message=HOT_LEAD_TEXT,
                next_question=None,
            )

        return StepResult(
            is_terminal=False,
            status=LeadStatus.IN_PROGRESS,
            message=None,
            next_question=next_q,
        )

    def reset(self) -> None:
        """Start a brand-new session from scratch."""
        logger.info("Resetting session {}", self.session.session_id)
        self.session = Session()
        self.questions = build_question_set()
        self._index = 0

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _reject(self, question: Question) -> None:
        from datetime import datetime

        self.session.conversation.status = LeadStatus.NOT_QUALIFIED
        self.session.conversation.rejection_reason = question.key.value
        self.session.ended_at = datetime.utcnow()
        logger.info(
            "Session {} NOT_QUALIFIED at question '{}'",
            self.session.session_id, question.key.value,
        )

    def _qualify_hot_lead(self) -> None:
        from datetime import datetime

        self.session.conversation.status = LeadStatus.HOT_LEAD
        self.session.ended_at = datetime.utcnow()
        logger.success("Session {} -> HOT LEAD! score={}", self.session.session_id, self.session.lead_score)


class StepResult:
    """Lightweight result object returned after each submitted answer."""

    def __init__(
        self,
        is_terminal: bool,
        status: LeadStatus,
        message: Optional[str],
        next_question: Optional[Question],
        needs_clarification: bool = False,
    ) -> None:
        self.is_terminal = is_terminal
        self.status = status
        self.message = message
        self.next_question = next_question
        self.needs_clarification = needs_clarification

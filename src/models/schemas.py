"""
src/models/schemas.py
----------------------
Pydantic v2 data models representing the core domain of the application:
Questions, Answers, Conversation turns, Lead qualification status, and
the overall Session / Transcript objects used for export and analytics.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class AnswerType(str, Enum):
    YES = "YES"
    NO = "NO"
    UNKNOWN = "UNKNOWN"
    EMPTY = "EMPTY"


class LeadStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    HOT_LEAD = "HOT_LEAD"
    NOT_QUALIFIED = "NOT_QUALIFIED"


class QuestionKey(str, Enum):
    HOME_OWNERSHIP = "home_ownership"
    BUDGET = "budget"
    TIMELINE = "timeline"


class Question(BaseModel):
    """A single qualification question asked by the assistant."""

    key: QuestionKey
    order: int
    text: str
    rejection_message: str = "Thank you for calling. Unfortunately you do not qualify at this time. Have a wonderful day."


class Answer(BaseModel):
    """A user's answer to a given question, including raw and parsed form."""

    raw_text: str
    parsed: AnswerType
    confidence: float = Field(ge=0.0, le=100.0, default=0.0)
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    @field_validator("raw_text")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()


class ConversationTurn(BaseModel):
    """One exchange: the question asked + the answer received (if any)."""

    question: Question
    answer: Optional[Answer] = None
    asked_at: datetime = Field(default_factory=datetime.utcnow)


class Conversation(BaseModel):
    """The full sequence of turns in a single session."""

    turns: List[ConversationTurn] = Field(default_factory=list)
    status: LeadStatus = LeadStatus.IN_PROGRESS
    rejection_reason: Optional[str] = None

    def add_turn(self, turn: ConversationTurn) -> None:
        self.turns.append(turn)


class Session(BaseModel):
    """Top-level session object — one per app run / one per qualified caller."""

    session_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    started_at: datetime = Field(default_factory=datetime.utcnow)
    ended_at: Optional[datetime] = None
    conversation: Conversation = Field(default_factory=Conversation)
    lead_score: int = 0

    def duration_seconds(self) -> float:
        end = self.ended_at or datetime.utcnow()
        return (end - self.started_at).total_seconds()


class Transcript(BaseModel):
    """Flat, exportable view of a session — used for TXT/JSON export."""

    session_id: str
    started_at: datetime
    ended_at: Optional[datetime]
    duration_seconds: float
    status: LeadStatus
    lead_score: int
    lines: List[str]

    @classmethod
    def from_session(cls, session: Session) -> "Transcript":
        lines: List[str] = []
        for turn in session.conversation.turns:
            lines.append(f"ASSISTANT: {turn.question.text}")
            if turn.answer:
                lines.append(f"USER: {turn.answer.raw_text}  [{turn.answer.parsed.value}]")
        return cls(
            session_id=session.session_id,
            started_at=session.started_at,
            ended_at=session.ended_at,
            duration_seconds=session.duration_seconds(),
            status=session.conversation.status,
            lead_score=session.lead_score,
            lines=lines,
        )

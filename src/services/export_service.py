"""
src/services/export_service.py
--------------------------------
Generates downloadable artifacts from a completed Session: a plain-text
transcript, a structured JSON transcript, and ensures a session log
entry exists. All files are written into the `exports/` directory.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Tuple

from config import settings
from src.models.schemas import Session, Transcript
from src.utils.logger import get_logger

logger = get_logger()


class ExportService:
    """Builds and persists transcript exports for a given session."""

    def __init__(self, export_dir: Path | None = None) -> None:
        self.export_dir = export_dir or settings.EXPORT_DIR
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def build_transcript(self, session: Session) -> Transcript:
        return Transcript.from_session(session)

    def export_txt(self, session: Session) -> Tuple[str, bytes]:
        transcript = self.build_transcript(session)
        header = (
            f"VOICE LEAD QUALIFIER — SESSION TRANSCRIPT\n"
            f"Session ID : {transcript.session_id}\n"
            f"Started    : {transcript.started_at.isoformat()}\n"
            f"Ended      : {transcript.ended_at.isoformat() if transcript.ended_at else 'N/A'}\n"
            f"Duration   : {transcript.duration_seconds:.1f}s\n"
            f"Status     : {transcript.status.value}\n"
            f"Lead Score : {transcript.lead_score}\n"
            + ("-" * 60) + "\n\n"
        )
        body = "\n".join(transcript.lines)
        content = header + body + "\n"

        filename = f"transcript_{transcript.session_id}.txt"
        path = self.export_dir / filename
        path.write_text(content, encoding="utf-8")
        logger.info("Exported TXT transcript to {}", path)
        return filename, content.encode("utf-8")

    def export_json(self, session: Session) -> Tuple[str, bytes]:
        transcript = self.build_transcript(session)
        payload = transcript.model_dump(mode="json")
        content = json.dumps(payload, indent=2, default=str)

        filename = f"transcript_{transcript.session_id}.json"
        path = self.export_dir / filename
        path.write_text(content, encoding="utf-8")
        logger.info("Exported JSON transcript to {}", path)
        return filename, content.encode("utf-8")

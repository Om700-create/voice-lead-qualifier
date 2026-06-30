"""
src/speech/stt.py
------------------
Speech-to-text layer. Records audio from the local microphone using
sounddevice, then transcribes it fully offline using OpenAI's Whisper
model (run locally — no API calls, no internet required after the
model weights are cached on first run).
"""
from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Optional

import numpy as np
import sounddevice as sd
import soundfile as sf

from config import settings
from src.utils.logger import get_logger

logger = get_logger()


class MicrophoneUnavailableError(RuntimeError):
    """Raised when no working input audio device can be found."""


class TranscriptionError(RuntimeError):
    """Raised when Whisper fails to transcribe the captured audio."""


class SpeechToTextService:
    """Wraps microphone capture + local Whisper transcription."""

    def __init__(self, model_size: Optional[str] = None) -> None:
        self.model_size = model_size or settings.WHISPER_MODEL_SIZE
        self._model = None  # lazy-loaded — Whisper model load is expensive

    # ------------------------------------------------------------------
    def _ensure_model_loaded(self):
        if self._model is None:
            import whisper  # imported lazily to keep app startup fast

            logger.info("Loading Whisper model '{}' (first run will download weights)...", self.model_size)
            try:
                self._model = whisper.load_model(self.model_size)
            except Exception as exc:  # pragma: no cover - environment dependent
                logger.exception("Failed to load Whisper model")
                raise TranscriptionError(f"Could not load Whisper model: {exc}") from exc
        return self._model

    def list_input_devices(self) -> list[dict]:
        try:
            devices = sd.query_devices()
        except Exception as exc:  # pragma: no cover
            logger.error("Could not query audio devices: {}", exc)
            return []
        return [d for d in devices if d.get("max_input_channels", 0) > 0]

    def record_audio(self, duration_seconds: Optional[int] = None) -> Path:
        """
        Records `duration_seconds` of audio from the default microphone
        and writes it to a temp WAV file. Raises MicrophoneUnavailableError
        if no input device is present or recording fails.
        """
        duration = duration_seconds or settings.RECORD_SECONDS
        sample_rate = settings.SAMPLE_RATE

        if not self.list_input_devices():
            raise MicrophoneUnavailableError(
                "No microphone input device detected. Please connect a microphone "
                "and check your OS sound settings."
            )

        logger.info("Recording {}s of audio at {}Hz...", duration, sample_rate)
        try:
            recording = sd.rec(
                int(duration * sample_rate),
                samplerate=sample_rate,
                channels=1,
                dtype="float32",
            )
            sd.wait()
        except Exception as exc:
            logger.exception("Audio recording failed")
            raise MicrophoneUnavailableError(f"Recording failed: {exc}") from exc

        if not np.any(recording):
            logger.warning("Captured audio is silent / empty.")

        tmp_path = Path(tempfile.mktemp(suffix=".wav"))
        sf.write(str(tmp_path), recording, sample_rate)
        logger.debug("Saved recording to {}", tmp_path)
        return tmp_path

    def transcribe_file(self, audio_path: Path) -> str:
        """Transcribes a WAV file on disk to text using local Whisper."""
        model = self._ensure_model_loaded()
        try:
            result = model.transcribe(
                str(audio_path),
                language=settings.WHISPER_LANGUAGE,
                fp16=False,
            )
            text = (result.get("text") or "").strip()
            logger.info("Transcription result: '{}'", text)
            return text
        except Exception as exc:
            logger.exception("Whisper transcription failed")
            raise TranscriptionError(f"Transcription failed: {exc}") from exc
        finally:
            try:
                audio_path.unlink(missing_ok=True)
            except Exception:  # pragma: no cover
                pass

    def listen_and_transcribe(self, duration_seconds: Optional[int] = None) -> str:
        """Convenience method: record from mic, then transcribe."""
        audio_path = self.record_audio(duration_seconds)
        return self.transcribe_file(audio_path)

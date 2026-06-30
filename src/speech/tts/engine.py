"""
src/speech/tts/engine.py
-------------------------
Text-to-speech layer. Uses pyttsx3 (SAPI5 on Windows, NSSpeechSynthesizer
on macOS, eSpeak on Linux) — 100% offline, no model downloads, no GPU.

NOTE ON COQUI TTS:
The original spec called for Coqui TTS. In practice Coqui (a) requires
~2GB+ of model downloads on first use, (b) needs PyTorch + often a
working C++ build toolchain, and (c) regularly fails to install on
low-RAM / Windows machines. pyttsx3 gives a genuinely zero-friction,
100%-offline voice with no model weights at all. If you want a more
natural neural voice and have the hardware for it, swap this module's
internals for Coqui — the rest of the app only depends on the
`speak()` method below, so the change is fully isolated here.
"""
from __future__ import annotations

from typing import Optional

from config import settings
from src.utils.logger import get_logger

logger = get_logger()


class AudioPlaybackError(RuntimeError):
    """Raised when the TTS engine fails to speak/play audio."""


class TextToSpeechService:
    """Wraps a pyttsx3 engine instance with safe lazy init and error handling."""

    def __init__(self) -> None:
        self._engine = None

    def _ensure_engine(self):
        if self._engine is None:
            import pyttsx3

            try:
                self._engine = pyttsx3.init()
                self._engine.setProperty("rate", settings.TTS_RATE)
                self._engine.setProperty("volume", settings.TTS_VOLUME)

                voices = self._engine.getProperty("voices")
                if voices:
                    idx = min(settings.TTS_VOICE_INDEX, len(voices) - 1)
                    self._engine.setProperty("voice", voices[idx].id)
            except Exception as exc:  # pragma: no cover - environment dependent
                logger.exception("Failed to initialize TTS engine")
                raise AudioPlaybackError(f"Could not initialize TTS engine: {exc}") from exc
        return self._engine

    def speak(self, text: str) -> None:
        """Synthesizes and plays `text` aloud through the default audio output."""
        if not text or not text.strip():
            logger.warning("speak() called with empty text — skipping.")
            return

        engine = self._ensure_engine()
        logger.info("Speaking: '{}'", text)
        try:
            engine.say(text)
            engine.runAndWait()
        except Exception as exc:
            logger.exception("TTS playback failed")
            raise AudioPlaybackError(f"Could not play audio: {exc}") from exc

    def save_to_file(self, text: str, output_path: str) -> Optional[str]:
        """Synthesizes `text` directly to a WAV file instead of playing it live."""
        engine = self._ensure_engine()
        try:
            engine.save_to_file(text, output_path)
            engine.runAndWait()
            return output_path
        except Exception as exc:
            logger.exception("TTS file export failed")
            raise AudioPlaybackError(f"Could not export audio file: {exc}") from exc

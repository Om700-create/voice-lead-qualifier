"""
app.py
------
Streamlit presentation layer for the Voice Lead Qualifier.
This file is intentionally "thin" — all business logic lives in
src/logic/qualifier.py, all speech I/O lives in src/speech/, all
persistence in src/services/. This file only wires them together and
renders UI.
"""
from __future__ import annotations

import time
from pathlib import Path

import streamlit as st

from config import settings
from src.logic.qualifier import GREETING_TEXT, LeadQualifierEngine
from src.models.schemas import AnswerType, LeadStatus
from src.services.export_service import ExportService
from src.speech.stt import MicrophoneUnavailableError, SpeechToTextService, TranscriptionError
from src.speech.tts.engine import AudioPlaybackError, TextToSpeechService
from src.utils.logger import get_logger

logger = get_logger()

st.set_page_config(
    page_title=settings.APP_NAME,
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ----------------------------------------------------------------------
# Styling
# ----------------------------------------------------------------------
def inject_css() -> None:
    css_path = Path(settings.ASSETS_DIR) / "styles" / "css" / "theme.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


# ----------------------------------------------------------------------
# Session state bootstrap
# ----------------------------------------------------------------------
def init_state() -> None:
    if "engine" not in st.session_state:
        st.session_state.engine = LeadQualifierEngine()
    if "history" not in st.session_state:
        st.session_state.history = []  # list of {"role": "assistant"|"user", "text": str}
    if "greeted" not in st.session_state:
        st.session_state.greeted = False
    if "stt" not in st.session_state:
        st.session_state.stt = SpeechToTextService()
    if "tts" not in st.session_state:
        st.session_state.tts = TextToSpeechService()
    if "session_start_time" not in st.session_state:
        st.session_state.session_start_time = time.time()
    if "last_error" not in st.session_state:
        st.session_state.last_error = None
    if "voice_enabled" not in st.session_state:
        st.session_state.voice_enabled = True
    if "manual_input" not in st.session_state:
        st.session_state.manual_input = ""


def say(text: str) -> None:
    """Adds an assistant message to history and (optionally) speaks it aloud."""
    st.session_state.history.append({"role": "assistant", "text": text})
    if st.session_state.voice_enabled:
        try:
            st.session_state.tts.speak(text)
        except AudioPlaybackError as exc:
            st.session_state.last_error = f"Voice playback unavailable: {exc}"
            logger.warning("TTS error suppressed in UI: {}", exc)


def hear(text: str) -> None:
    st.session_state.history.append({"role": "user", "text": text})


def reset_conversation() -> None:
    st.session_state.engine.reset()
    st.session_state.history = []
    st.session_state.greeted = False
    st.session_state.session_start_time = time.time()
    st.session_state.last_error = None


# ----------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------
def render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            "<div style='text-align:center; font-size:2.4rem;'>🏠⚡</div>"
            "<h2 style='text-align:center; margin-top:0;'>RenovaLead</h2>"
            "<p style='text-align:center; color:#9aa4b2; margin-top:-0.6rem;'>"
            "Voice Lead Qualifier</p>",
            unsafe_allow_html=True,
        )
        st.divider()

        st.toggle("🔊 Voice output", key="voice_enabled")

        st.caption("Session timer")
        elapsed = time.time() - st.session_state.session_start_time
        st.metric("Elapsed", f"{elapsed:0.0f}s")

        engine = st.session_state.engine
        answered = len(engine.session.conversation.turns)
        total = len(engine.questions)
        st.caption("Progress")
        st.progress(min(answered / max(total, 1), 1.0))

        st.caption("Lead score")
        score_pct = int(100 * engine.session.lead_score / max(total, 1))
        st.markdown(
            f"<div class='lead-score-track'><div class='lead-score-fill' "
            f"style='width:{score_pct}%;'></div></div>",
            unsafe_allow_html=True,
        )

        st.divider()
        if st.button("🔄 Reset Conversation", use_container_width=True):
            reset_conversation()
            st.rerun()

        st.divider()
        st.caption("Export transcript")
        export_service = ExportService()
        col1, col2 = st.columns(2)
        with col1:
            if st.button("⬇️ TXT", use_container_width=True):
                fname, data = export_service.export_txt(engine.session)
                st.download_button("Save .txt", data=data, file_name=fname, mime="text/plain", use_container_width=True)
        with col2:
            if st.button("⬇️ JSON", use_container_width=True):
                fname, data = export_service.export_json(engine.session)
                st.download_button("Save .json", data=data, file_name=fname, mime="application/json", use_container_width=True)

        st.divider()
        with st.expander("⚙️ Microphone diagnostics"):
            devices = st.session_state.stt.list_input_devices()
            if devices:
                for d in devices:
                    st.write(f"🎤 {d.get('name', 'Unknown device')}")
            else:
                st.warning("No input devices detected.")


# ----------------------------------------------------------------------
# Main conversation panel
# ----------------------------------------------------------------------
def render_status_badge(engine: LeadQualifierEngine) -> None:
    status = engine.session.conversation.status
    if status == LeadStatus.HOT_LEAD:
        st.markdown("<span class='status-badge badge-hot'>🔥 HOT LEAD</span>", unsafe_allow_html=True)
    elif status == LeadStatus.NOT_QUALIFIED:
        st.markdown("<span class='status-badge badge-cold'>❌ NOT QUALIFIED</span>", unsafe_allow_html=True)
    else:
        st.markdown("<span class='status-badge badge-progress'>🟦 IN PROGRESS</span>", unsafe_allow_html=True)


def render_history() -> None:
    for msg in st.session_state.history:
        css_class = "chat-bubble-assistant" if msg["role"] == "assistant" else "chat-bubble-user"
        speaker = "🤖 Assistant" if msg["role"] == "assistant" else "🧑 You"
        st.markdown(
            f"<div class='{css_class}'><b>{speaker}:</b><br>{msg['text']}</div>",
            unsafe_allow_html=True,
        )


def process_answer(raw_text: str) -> None:
    """Feeds a transcribed/typed answer into the engine and updates UI state."""
    engine = st.session_state.engine
    hear(raw_text)
    result = engine.submit_answer(raw_text)

    if result.needs_clarification:
        say(result.message)
        return

    if result.is_terminal:
        say(result.message)
        return

    if result.next_question:
        say(result.next_question.text)


def render_main() -> None:
    engine: LeadQualifierEngine = st.session_state.engine

    st.markdown("<div class='assistant-avatar'>🤖</div>", unsafe_allow_html=True)
    st.markdown(f"<h2 style='text-align:center;'>{settings.APP_NAME}</h2>", unsafe_allow_html=True)
    st.markdown("<p style='text-align:center; color:#9aa4b2;'>Speak naturally — yes/no answers are all I need.</p>", unsafe_allow_html=True)

    col_a, col_b, col_c = st.columns([1, 2, 1])
    with col_b:
        render_status_badge(engine)

    st.markdown("<br>", unsafe_allow_html=True)

    # Greet on first load.
    if not st.session_state.greeted:
        say(GREETING_TEXT)
        first_q = engine.current_question()
        if first_q:
            say(first_q.text)
        st.session_state.greeted = True

    if st.session_state.last_error:
        st.error(st.session_state.last_error)

    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    render_history()
    st.markdown("</div>", unsafe_allow_html=True)

    if engine.is_complete():
        if engine.session.conversation.status == LeadStatus.HOT_LEAD:
            st.balloons()
            st.success("🔥 Hot Lead qualified! Transcript ready for export in the sidebar.")
        else:
            st.info("This lead did not qualify. You can reset to start a new call.")
        return

    st.markdown("<div class='glass-card' style='text-align:center;'>", unsafe_allow_html=True)
    st.markdown(
        "<div class='mic-button'>🎙️</div>"
        "<p style='color:#9aa4b2; margin-top:0.6rem;'>Click below to record your answer</p>",
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        record_seconds = st.slider("Recording length (sec)", 2, 10, settings.RECORD_SECONDS, key="rec_secs")
    with col2:
        st.write("")
        st.write("")
        record_clicked = st.button("🎤 Record Answer", use_container_width=True, type="primary")

    if record_clicked:
        with st.spinner("Listening..."):
            try:
                raw_text = st.session_state.stt.listen_and_transcribe(record_seconds)
                st.session_state.last_error = None
            except MicrophoneUnavailableError as exc:
                st.session_state.last_error = str(exc)
                raw_text = None
            except TranscriptionError as exc:
                st.session_state.last_error = f"Could not understand audio: {exc}"
                raw_text = None
            except Exception as exc:  # pragma: no cover
                logger.exception("Unexpected error during voice capture")
                st.session_state.last_error = f"Unexpected error: {exc}"
                raw_text = None

        if raw_text:
            process_answer(raw_text)
        st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("⌨️ Or type your answer instead (no microphone needed)"):
        typed = st.text_input("Your answer", key="manual_input", label_visibility="collapsed", placeholder="yes / no")
        if st.button("Submit typed answer", use_container_width=True):
            if typed.strip():
                process_answer(typed)
                st.rerun()
            else:
                st.warning("Please type yes or no before submitting.")


def main() -> None:
    inject_css()
    init_state()
    render_sidebar()
    render_main()


if __name__ == "__main__":
    main()

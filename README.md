# 🎙️ Voice Lead Qualifier

A fully offline, voice-driven lead qualification assistant for home renovation businesses — built with **Streamlit**, **OpenAI Whisper** (local), and **pyttsx3**. No paid APIs, no cloud dependencies, no subscriptions. Everything runs on your own machine.

![Status](https://img.shields.io/badge/status-active-success)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Offline](https://img.shields.io/badge/100%25-offline-orange)

---

## 📖 Overview

Voice Lead Qualifier simulates an automated phone-screening assistant for a home renovation company. It asks three qualifying questions by voice, listens to spoken (or typed) yes/no answers, and instantly classifies the caller as a **🔥 Hot Lead** or **Not Qualified** — exiting the conversation the moment a disqualifying answer is given, exactly like a real call-screening IVR.

**Conversation flow:**

```
Greeting
   │
   ▼
"Do you own your home?" ──NO──► Reject & end call
   │ YES
   ▼
"Is your renovation budget over $10,000?" ──NO──► Reject & end call
   │ YES
   ▼
"Are you planning to start within 3 months?" ──NO──► Reject & end call
   │ YES
   ▼
🔥 HOT LEAD — "transferring to a specialist"
```

### Why pyttsx3 instead of Coqui TTS?

The original spec called for Coqui TTS. In practice, Coqui requires multi-gigabyte model downloads, a working PyTorch install, and often a C++ build toolchain — this regularly fails on Windows machines with limited RAM and no GPU. **pyttsx3** wraps your OS's native speech engine (SAPI5 on Windows, NSSpeechSynthesizer on macOS, eSpeak-NG on Linux): zero downloads, zero GPU requirement, 100% offline, works the moment you `pip install`. The TTS layer is fully isolated in `src/speech/tts/engine.py` — swap in Coqui there if you want a more natural neural voice and have the hardware for it.

---

## 🏗️ Architecture

Clean Architecture with strict separation of concerns. The business logic (`src/logic`) has **zero** dependency on Streamlit, Whisper, or pyttsx3 — it's pure Python and fully unit-testable in isolation.

```
┌─────────────────────────────────────────────┐
│              Presentation (app.py)           │   Streamlit UI, session_state
├─────────────────────────────────────────────┤
│   Services        │   Speech                 │   Export (TXT/JSON) │ STT (Whisper)
│  (src/services)   │  (src/speech)            │                     │ TTS (pyttsx3)
├─────────────────────────────────────────────┤
│              Business Logic (src/logic)      │   LeadQualifierEngine state machine
├─────────────────────────────────────────────┤
│   Models (src/models)  │  Utils (src/utils)  │   Pydantic schemas  │ Logger, fuzzy matcher
├─────────────────────────────────────────────┤
│              Configuration (config.py)        │   Pydantic Settings, .env support
└─────────────────────────────────────────────┘
```

**Key design decisions:**
- **Dependency direction**: UI → Services/Speech → Logic → Models/Utils → Config. Nothing in `logic/` or `models/` imports from `app.py`, `streamlit`, `whisper`, or `pyttsx3`.
- **State machine**: `LeadQualifierEngine` advances one question at a time, classifies each answer, and returns a `StepResult` — the UI only renders what it's told.
- **Fuzzy matching**: `rapidfuzz` token-set matching handles misspellings, filler words, and natural speech variance ("um yeah I think so" → YES).

---

## 📁 Folder Structure

```
voice-lead-qualifier/
├── app.py                      # Streamlit entry point (presentation layer)
├── config.py                   # Pydantic Settings (env-driven configuration)
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── Makefile
├── LICENSE
├── pytest.ini
├── assets/
│   ├── styles/css/theme.css     # Dark glassmorphism theme
│   ├── images/                  # Logo placeholder
│   └── audio/                   # Optional sound effects
├── src/
│   ├── core/                    # (reserved for future cross-cutting concerns)
│   ├── models/schemas.py        # Pydantic models: Question, Answer, Conversation, Session, Transcript
│   ├── logic/qualifier.py       # LeadQualifierEngine — the qualification state machine
│   ├── speech/stt.py            # Whisper-based speech-to-text + mic capture
│   ├── speech/tts/engine.py     # pyttsx3-based text-to-speech
│   ├── services/export_service.py  # TXT/JSON transcript export
│   ├── utils/logger.py          # Loguru configuration
│   ├── utils/text_normalizer.py # Fuzzy yes/no classification
│   └── ui/                      # (reserved for extracted UI components)
├── tests/                       # PyTest suite (23 tests, logic/normalizer/export covered)
├── logs/                        # Rotating daily log files (gitignored)
├── exports/                     # Generated transcript.txt / transcript.json (gitignored)
├── screenshots/                 # Placeholder for README screenshots
└── .github/workflows/ci.yml     # GitHub Actions: install + pytest on every push
```

---

## 🚀 Installation

### Prerequisites
- Python 3.12
- A working microphone (optional — typed input is fully supported as a fallback)
- ~2 GB free disk space (Whisper `base` model + PyTorch)
- **Linux only**: `sudo apt-get install espeak-ng portaudio19-dev ffmpeg`
- **macOS**: `brew install portaudio ffmpeg` (pyttsx3 uses the built-in `NSSpeechSynthesizer`, no install needed)
- **Windows**: works out of the box — SAPI5 (TTS) is built into Windows

### Setup

```bash
git clone <your-repo-url>
cd voice-lead-qualifier

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env             # optional — defaults work out of the box

streamlit run app.py
```

The app opens at `http://localhost:8501`. On first run, Whisper will download the `base` model (~140 MB) to your local cache — this happens **once**, fully offline thereafter.

### Using the Makefile (Linux/macOS)

```bash
make install      # creates .venv and installs dependencies
make run           # launches the Streamlit app
make test          # runs the full PyTest suite with coverage
make clean          # removes .venv, caches, and build artifacts
```

---

## 🎤 Running

1. Launch the app (`streamlit run app.py`).
2. The assistant greets you and asks the first question aloud.
3. Click **🎤 Record Answer**, speak your answer, and wait for transcription.
4. No microphone? Use the **⌨️ type your answer instead** expander.
5. Watch the status badge update in real time: 🟦 In Progress → 🔥 Hot Lead or ❌ Not Qualified.
6. Export the transcript as **.txt** or **.json** from the sidebar at any time.
7. Click **🔄 Reset Conversation** to start a new call.

---

## 🧪 Testing

```bash
pytest -v --cov=src --cov-report=term-missing
```

The suite (23 tests) covers:
- **Fuzzy answer classification** — exact matches, filler words, punctuation, misspellings, empty/gibberish input
- **State machine** — full YES path to Hot Lead, rejection at each of the 3 questions, unclear-answer re-prompting, reset behavior, post-completion guard
- **Export service** — TXT and JSON transcript generation for both Hot Lead and Not Qualified outcomes

CI runs this same suite automatically on every push via GitHub Actions (`.github/workflows/ci.yml`).

---

## 🐳 Docker

```bash
docker compose up -d --build
```

> **Note:** Live microphone capture does not work inside a standard container without explicit host audio device passthrough. The Docker image is intended for CI, headless testing, or deployments using the **typed-answer** fallback. To pass through audio on Linux, uncomment the `devices: - "/dev/snd:/dev/snd"` line in `docker-compose.yml`.

---

## 🛠️ Troubleshooting

| Issue | Fix |
|---|---|
| `MicrophoneUnavailableError` | Check OS sound settings; confirm a mic shows up in the sidebar's "Microphone diagnostics" panel. |
| Whisper model download fails | Check internet access for the **first run only**; afterwards it's cached locally and works fully offline. |
| No sound on Linux | Install `espeak-ng`: `sudo apt-get install espeak-ng`. |
| `sounddevice` import error | Install PortAudio: `sudo apt-get install portaudio19-dev` (Linux) or `brew install portaudio` (macOS). |
| Slow transcription | Switch `WHISPER_MODEL_SIZE` to `tiny` in `.env` for faster (slightly less accurate) results. |
| App doesn't pick up `.env` changes | Restart the Streamlit server — `.env` is loaded once at process start via `pydantic-settings`. |

---

## 📸 Screenshots

> Placeholders — see `screenshots/README.md` for the expected filenames. Add your own captures of: main dashboard, hot lead result, not-qualified result, and the sidebar diagnostics panel.

---

## 🔮 Future Improvements

- Multi-language support (Whisper already supports 90+ languages — wire up a language selector)
- Swap pyttsx3 for Coqui TTS or Piper for a more natural neural voice (hardware permitting)
- Persistent SQLite session store for analytics across multiple calls
- CRM webhook integration (still 100% optional/local — e.g. write to a local CSV a CRM can poll)
- Real-time waveform visualization driven by actual mic input levels (currently a CSS animation)
- Configurable question sets via JSON/YAML instead of hardcoded `build_question_set()`

---

## 📄 License

MIT — see [LICENSE](LICENSE).

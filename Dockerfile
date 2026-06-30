# Voice Lead Qualifier — Dockerfile
# NOTE: Live microphone capture does not work inside a standard Docker
# container (no host audio device passthrough by default). This image is
# provided for CI/testing and for deployments where answers are typed
# instead of spoken, or where the host audio device is explicitly
# passed through (e.g. --device /dev/snd on Linux).

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps: ffmpeg for Whisper, espeak-ng for pyttsx3 on Linux,
# portaudio for sounddevice.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    espeak-ng \
    libportaudio2 \
    portaudio19-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

RUN mkdir -p logs exports

EXPOSE 8501

HEALTHCHECK CMD curl --fail http://localhost:8501/_stcore/health || exit 1

ENTRYPOINT ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]

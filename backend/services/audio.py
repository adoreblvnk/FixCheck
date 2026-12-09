from __future__ import annotations

import asyncio
import subprocess
import tempfile
from pathlib import Path

from google import genai
from google.genai import types

from backend.config import Settings

SUPPORTED_AUDIO_EXTENSIONS = {".webm", ".mp4", ".m4a", ".wav", ".mp3", ".ogg"}


class AudioTranscriptionError(RuntimeError):
    """Raised when audio normalization or Gemini transcription fails."""


def _normalize_to_wav(audio_bytes: bytes, filename: str) -> bytes:
    suffix = Path(filename or "audio.webm").suffix.lower() or ".webm"
    if suffix not in SUPPORTED_AUDIO_EXTENSIONS:
        raise AudioTranscriptionError(
            f"Unsupported audio format '{suffix}'. Supported: {', '.join(sorted(SUPPORTED_AUDIO_EXTENSIONS))}."
        )

    with tempfile.NamedTemporaryFile(suffix=suffix) as src, tempfile.NamedTemporaryFile(suffix=".wav") as dst:
        src.write(audio_bytes)
        src.flush()

        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                src.name,
                "-ar",
                "16000",
                "-ac",
                "1",
                "-f",
                "wav",
                dst.name,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            err = (proc.stderr or proc.stdout or "ffmpeg failed").strip().splitlines()[-1]
            raise AudioTranscriptionError(f"Audio normalization failed: {err}")

        wav_bytes = Path(dst.name).read_bytes()
        if not wav_bytes:
            raise AudioTranscriptionError("Normalized audio is empty.")
        return wav_bytes


def transcribe_audio_sync(audio_bytes: bytes, filename: str, settings: Settings) -> str:
    if not audio_bytes:
        raise AudioTranscriptionError("Uploaded audio file is empty.")
    if not settings.gemini_api_key.strip():
        raise AudioTranscriptionError("GEMINI_API_KEY is not configured.")

    wav_bytes = _normalize_to_wav(audio_bytes, filename)

    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        response = client.models.generate_content(
            model=settings.gemini_transcription_model,
            contents=[
                "Transcribe this electronics repair shop voice note verbatim in plain English. "
                "Return only the transcript text without commentary.",
                types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
            ],
        )
    except Exception as exc:
        raise AudioTranscriptionError(f"Gemini transcription failed: {exc}") from exc

    transcript = (response.text or "").strip()
    if not transcript:
        raise AudioTranscriptionError("Gemini returned an empty transcript.")
    return transcript


async def transcribe_audio(audio_bytes: bytes, filename: str, settings: Settings) -> str:
    return await asyncio.to_thread(transcribe_audio_sync, audio_bytes, filename, settings)

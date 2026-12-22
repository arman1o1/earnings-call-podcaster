"""Multi-speaker podcast audio synthesis via Gemini TTS with 24 kHz WAV serialization."""

from __future__ import annotations

import logging
import os
import pathlib
import wave
from typing import Any

from alphacast.config import get_tts_model

logger = logging.getLogger(__name__)


def wave_file(
    filename: str,
    pcm: bytes,
    channels: int = 1,
    rate: int = 24000,
    sample_width: int = 2,
) -> str:
    """Save raw PCM audio bytes into a standard WAV container."""
    if not pcm:
        raise ValueError("PCM audio payload must not be empty.")
    frame_size = channels * sample_width
    if frame_size <= 0 or len(pcm) % frame_size != 0:
        raise ValueError(
            f"PCM payload length ({len(pcm)}) must be a multiple of frame size ({frame_size})."
        )

    path = pathlib.Path(filename).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return str(path)


def generate_mock_pcm(duration_seconds: float = 1.0, rate: int = 24000) -> bytes:
    """Generate silent 24 kHz 16-bit mono PCM bytes for offline testing."""
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be positive.")
    total_samples = max(1, int(duration_seconds * rate))
    return bytes(total_samples * 2)  # 2 bytes per 16-bit sample


def _extract_audio_payload(response: Any) -> tuple[bytes, str]:
    """Safely extract inline audio bytes and MIME type from a Gemini generate_content response."""
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        raise RuntimeError("Gemini TTS response contained no candidates.")
    content = getattr(candidates[0], "content", None)
    parts = getattr(content, "parts", None) or []
    if not parts:
        raise RuntimeError("Gemini TTS response contained no content parts.")
    for part in parts:
        inline_data = getattr(part, "inline_data", None)
        data = getattr(inline_data, "data", None)
        if isinstance(data, (bytes, bytearray)) and data:
            mime_type = str(getattr(inline_data, "mime_type", "") or "")
            return bytes(data), mime_type
    raise RuntimeError("Gemini TTS response contained no inline audio bytes.")


def _extract_pcm_bytes(response: Any) -> bytes:
    """Safely extract inline audio bytes from a Gemini generate_content response."""
    data, _ = _extract_audio_payload(response)
    return data


def generate_podcast_audio(
    podcast_script: str,
    tool_context: Any = None,
    filename: str = "earnings_podcast",
    force_mock: bool = False,
) -> dict[str, Any]:
    """Generate multi-speaker podcast audio using Gemini TTS.

    Speakers:
      - Brenda (Bull analyst) -> Voice 'Kore'
      - Sam (Bear skeptic)   -> Voice 'Puck'

    Args:
        podcast_script: Dialogue formatted text ('Brenda: ... \\n\\n Sam: ...').
        tool_context: Optional ADK ToolContext.
        filename: Target WAV filename or path.
        force_mock: If True, bypasses the Gemini API and writes deterministic mock PCM audio.

    Returns:
        Dictionary with status, message, file_path, file_size, and mode.
    """
    _ = tool_context
    if not podcast_script or not podcast_script.strip():
        raise ValueError("podcast_script must not be empty.")

    target_name = filename if filename.lower().endswith(".wav") else f"{filename}.wav"
    file_path = pathlib.Path(target_name).resolve()

    if force_mock:
        pcm_bytes = generate_mock_pcm(duration_seconds=2.0)
        saved_path = wave_file(str(file_path), pcm_bytes)
        return {
            "status": "success",
            "message": f"Generated mock audio to {saved_path}",
            "file_path": saved_path,
            "file_size": len(pcm_bytes),
            "mode": "mock",
        }

    try:
        from google import genai  # Lazy import so offline/mock runs don't require google-genai
        from google.genai import types

        api_key = os.getenv("GEMINI_API_KEY")
        client = genai.Client(api_key=api_key) if api_key else genai.Client()

        response = client.models.generate_content(
            model=get_tts_model(),
            contents=podcast_script.strip(),
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                        speaker_voice_configs=[
                            types.SpeakerVoiceConfig(
                                speaker="Brenda",
                                voice_config=types.VoiceConfig(
                                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                        voice_name="Kore"
                                    )
                                ),
                            ),
                            types.SpeakerVoiceConfig(
                                speaker="Sam",
                                voice_config=types.VoiceConfig(
                                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                        voice_name="Puck"
                                    )
                                ),
                            ),
                        ]
                    )
                ),
            ),
        )

        audio_bytes, mime_type = _extract_audio_payload(response)
        # Gemini 3.8 TTS returns a RIFF WAV container by default; avoid double-wrapping headers.
        if "wav" in mime_type.lower() or audio_bytes.startswith(b"RIFF"):
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_bytes(audio_bytes)
            saved_path = str(file_path)
        else:
            saved_path = wave_file(str(file_path), audio_bytes)
        return {
            "status": "success",
            "message": f"Generated live podcast audio to {saved_path}",
            "file_path": saved_path,
            "file_size": len(audio_bytes),
            "mode": "live",
        }
    except Exception as exc:
        err_msg = str(exc)
        logger.warning(
            "Live Gemini TTS failed (%s); writing deterministic mock fallback audio.",
            err_msg[:120],
        )
        pcm_bytes = generate_mock_pcm(duration_seconds=2.0)
        saved_path = wave_file(str(file_path), pcm_bytes)
        return {
            "status": "fallback",
            "message": f"TTS fallback applied: {err_msg[:100]}",
            "file_path": saved_path,
            "file_size": len(pcm_bytes),
            "mode": "fallback_mock",
        }

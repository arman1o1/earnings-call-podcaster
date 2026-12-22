"""Opt-in live Gemini API & TTS verification script (requires GEMINI_API_KEY)."""

from __future__ import annotations

import os
import pathlib
import sys
import wave

from dotenv import find_dotenv, load_dotenv

from alphacast.cli import run_alphacast_pipeline
from alphacast.config import get_podcast_model
from alphacast.tools.audio_tools import generate_podcast_audio

PROJECT_DIR = pathlib.Path(__file__).resolve().parent.parent


def run_live_gemini_review() -> bool:
    """Run live Gemini text, multi-speaker TTS, and end-to-end pipeline checks."""
    load_dotenv(find_dotenv())

    print("=" * 60)
    print("RUNNING LIVE GEMINI API REVIEW FOR ALPHACAST")
    print("=" * 60)

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY not found in environment.")
        return False

    print("GEMINI_API_KEY detected in environment.")
    from google import genai

    client = genai.Client(api_key=api_key)

    # 1. Test text model connectivity
    print("\n--- Test 1: Gemini Text & Reasoning ---")
    try:
        response = client.models.generate_content(
            model=get_podcast_model(),
            contents=(
                "Say 'AlphaCast system online' and provide one sentence summarizing why "
                "multi-speaker TTS is impactful for financial briefings."
            ),
        )
        print(f"Model Response:\n{(response.text or '').strip()}")
        print("PASS: Gemini text generation succeeded.")
    except Exception as exc:
        print(f"FAIL: Gemini text call failed: {exc}")
        return False

    # 2. Test multi-speaker TTS
    print("\n--- Test 2: Gemini Multi-Speaker TTS Synthesis ---")
    test_audio_path = PROJECT_DIR / "output" / "live_tts_review.wav"
    sample_dialogue = (
        "Brenda: Nvidia just beat estimates by eight percent, Sam! "
        "The AI infrastructure cycle is roaring.\n\n"
        "Sam: Eight percent is solid, Brenda, but trading at fifty times forward "
        "earnings leaves no room for any supply bottlenecks."
    )
    try:
        audio_res = generate_podcast_audio(
            podcast_script=sample_dialogue,
            filename=str(test_audio_path),
            force_mock=False,
        )
        print(f"Audio status: {audio_res.get('status')} ({audio_res.get('mode')})")
        print(f"Audio file: {audio_res.get('file_path')} ({audio_res.get('file_size')} bytes)")

        with wave.open(audio_res["file_path"], "rb") as wf:
            channels = wf.getnchannels()
            rate = wf.getframerate()
            duration = wf.getnframes() / float(rate)
            print(f"Audio properties: {channels} ch, {rate} Hz, {duration:.2f}s")
            assert channels == 1
            assert rate == 24000
            assert duration > 1.0

        print("PASS: Gemini Multi-Speaker TTS synthesis succeeded.")
    except Exception as exc:
        print(f"FAIL: Gemini TTS synthesis failed: {exc}")
        return False

    # 3. Test full live pipeline
    print("\n--- Test 3: End-to-End Live Pipeline (NVDA) ---")
    try:
        out_dir = PROJECT_DIR / "output"
        res = run_alphacast_pipeline(
            ticker="NVDA",
            quarter="Q3 FY2025",
            force_mock=False,
            skip_audio=False,
            output_dir=str(out_dir),
        )
        print(f"Pipeline succeeded for {res['ticker']}:")
        print(f"  Chart:  {res['chart_path']}")
        print(f"  Report: {res['report_path']}")
        print(f"  Audio:  {res['audio_path']}")
        print("PASS: End-to-end AlphaCast live pipeline validated.")
    except Exception as exc:
        print(f"FAIL: Live pipeline failed: {exc}")
        return False

    print("\n" + "=" * 60)
    print("ALL LIVE GEMINI API REVIEWS PASSED")
    print("=" * 60)
    return True


if __name__ == "__main__":
    sys.exit(0 if run_live_gemini_review() else 1)

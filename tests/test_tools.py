"""Unit and regression tests for AlphaCast tools and ADK callbacks."""

from __future__ import annotations

import io
import pathlib
import sys
import types
import wave
from typing import Any

import pytest

from alphacast.config import get_podcast_model, get_root_model, get_tts_model, validate_ticker
from alphacast.tools.audio_tools import (
    _extract_audio_payload,
    _extract_pcm_bytes,
    generate_mock_pcm,
    generate_podcast_audio,
    wave_file,
)
from alphacast.tools.callbacks import (
    audit_provenance_callback,
    filter_financial_sources_callback,
)
from alphacast.tools.chart_tools import generate_earnings_chart
from alphacast.tools.financial_tools import (
    compute_eps_surprise_pct,
    get_earnings_metrics,
    load_mock_metrics,
)
from alphacast.tools.report_tools import format_debrief_markdown, save_debrief_markdown


def test_validate_ticker_accepts_us_and_multiclass_symbols() -> None:
    assert validate_ticker(" nvda ") == "NVDA"
    assert validate_ticker("brk.b") == "BRK.B"
    assert validate_ticker("bf-b") == "BF-B"


@pytest.mark.parametrize("bad_ticker", ["", "INVALID_TOOLONG", "../etc", "NVDA;rm", "1234"])
def test_validate_ticker_rejects_invalid_symbols(bad_ticker: str) -> None:
    with pytest.raises(ValueError, match="not a valid US stock ticker"):
        validate_ticker(bad_ticker)


def test_model_env_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALPHACAST_ROOT_MODEL", "custom-root")
    monkeypatch.setenv("ALPHACAST_PODCAST_MODEL", "custom-podcast")
    monkeypatch.setenv("ALPHACAST_TTS_MODEL", "custom-tts")
    assert get_root_model() == "custom-root"
    assert get_podcast_model() == "custom-podcast"
    assert get_tts_model() == "custom-tts"


def test_mock_financial_metrics_loader_nvda_fixture() -> None:
    metrics = load_mock_metrics("NVDA")
    assert metrics["ticker"] == "NVDA"
    assert "revenue" in metrics
    assert metrics["eps_actual"] == 0.81
    assert metrics["source"] == "mock_fixture"


def test_mock_financial_metrics_preserves_non_nvda_ticker_and_quarter() -> None:
    metrics = load_mock_metrics("AAPL", quarter="Q4 FY2025")
    assert metrics["ticker"] == "AAPL"
    assert metrics["quarter"] == "Q4 FY2025"
    assert metrics["source"] == "fallback_default"


def test_get_earnings_metrics_force_mock() -> None:
    metrics = get_earnings_metrics("NVDA", quarter="Q4 FY2025", force_mock=True)
    assert metrics["ticker"] == "NVDA"
    assert metrics["quarter"] == "Q4 FY2025"
    assert isinstance(metrics["eps_surprise_pct"], (int, float))


def test_compute_eps_surprise_pct_deterministic() -> None:
    assert compute_eps_surprise_pct(0.81, 0.75) == pytest.approx(8.0)
    assert compute_eps_surprise_pct(-0.50, -1.00) == pytest.approx(50.0)
    assert compute_eps_surprise_pct(0.0, 0.0, raw_surprise=0.05) == pytest.approx(5.0)
    assert compute_eps_surprise_pct(0.0, 0.0, raw_surprise=None) == 0.0


def test_filter_financial_sources_callback_blocks_social_but_allows_medium_term() -> None:
    class SearchTool:
        name = "google_search"

    # Blocked queries
    assert filter_financial_sources_callback(
        SearchTool(), {"query": "NVDA earnings discussion reddit"}, None
    ) == {
        "error": "blocked_source",
        "reason": (
            "Queries targeting 'reddit.com' are restricted. "
            "Sourcing must use reputable financial news outlets."
        ),
    }
    res_medium_site = filter_financial_sources_callback(
        SearchTool(), {"query": "NVDA earnings site:medium.com"}, None
    )
    assert res_medium_site is not None
    assert res_medium_site["error"] == "blocked_source"

    # Regression: "medium-term" must NOT trigger medium.com block
    assert (
        filter_financial_sources_callback(
            SearchTool(), {"query": "NVDA medium-term revenue guidance Reuters"}, None
        )
        is None
    )

    # Ticker validation via callback
    class MetricTool:
        name = "get_earnings_metrics"

    assert filter_financial_sources_callback(MetricTool(), {"ticker": "NVDA"}, None) is None
    assert filter_financial_sources_callback(MetricTool(), {"ticker": "BRK.B"}, None) is None
    invalid = filter_financial_sources_callback(MetricTool(), {"ticker": "INVALID_TOOLONG"}, None)
    assert invalid is not None
    assert invalid["error"] == "invalid_ticker"


def test_audit_provenance_callback() -> None:
    class SearchTool:
        name = "google_search"

    class MetricTool:
        name = "get_earnings_metrics"

    class DummyContext:
        def __init__(self) -> None:
            self.state: dict[str, Any] = {}

    ctx = DummyContext()
    search_output = (
        "According to https://cnbc.com/nvda and https://reuters.com/tech, NVDA beat estimates."
    )
    res = audit_provenance_callback(SearchTool(), {"query": "NVDA earnings"}, ctx, search_output)
    assert isinstance(res, dict)
    assert "cnbc.com" in ctx.state["process_log"][0]
    assert "reuters.com" in ctx.state["process_log"][0]

    metric_res = audit_provenance_callback(
        MetricTool(),
        {"ticker": "NVDA"},
        ctx,
        {"ticker": "NVDA", "source": "mock_fixture"},
    )
    assert len(metric_res["process_log"]) == 2


def test_generate_earnings_chart_positive_and_negative_eps(tmp_path: pathlib.Path) -> None:
    mock_metrics = load_mock_metrics("NVDA")
    chart_file = tmp_path / "test_nvda_chart.png"
    result_path = generate_earnings_chart("NVDA", mock_metrics, str(chart_file))
    assert pathlib.Path(result_path).exists()
    assert pathlib.Path(result_path).stat().st_size > 1000

    # Regression: negative EPS & empty historical prices should render cleanly
    neg_metrics = {
        "eps_actual": -0.45,
        "eps_estimate": -0.30,
        "eps_surprise_pct": -50.0,
        "stock_price": "$12.50",
        "price_change_pct": -4.2,
        "historical_prices": [],
    }
    neg_chart = tmp_path / "test_neg_chart.png"
    neg_path = generate_earnings_chart("TEST", neg_metrics, str(neg_chart))
    assert pathlib.Path(neg_path).exists()
    assert pathlib.Path(neg_path).stat().st_size > 1000


def test_format_and_save_debrief_markdown_handles_negative_eps(tmp_path: pathlib.Path) -> None:
    content = format_debrief_markdown(
        ticker="TEST",
        quarter="Q2",
        metrics={
            "revenue": "$1.20B",
            "eps_actual": -0.45,
            "eps_estimate": -0.30,
            "eps_surprise_pct": -50.0,
            "stock_price": "$12.50",
            "price_change_pct": -4.2,
            "guidance_summary": "Cautious outlook.",
        },
        bull_case={
            "analyst_name": "Brenda",
            "bull_thesis": "Improving pipeline.",
            "topline_growth_highlight": "Bookings up.",
            "key_catalysts": ["Product launch"],
        },
        bear_case={
            "analyst_name": "Sam",
            "bear_thesis": "Cash burn persists.",
            "valuation_headwind": "High EV/sales.",
            "key_risks": ["Margin pressure"],
        },
        process_log=["Sourced via mock_fixture."],
    )
    assert "-$0.45" in content
    assert "$-0.45" not in content

    md_file = tmp_path / "test_report.md"
    saved = save_debrief_markdown(str(md_file), content)
    assert pathlib.Path(saved).read_text(encoding="utf-8") == content


def test_wave_file_and_audio_validation(tmp_path: pathlib.Path) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        wave_file(str(tmp_path / "empty.wav"), b"")

    with pytest.raises(ValueError, match="multiple of frame size"):
        wave_file(str(tmp_path / "odd.wav"), b"\x00\x01\x02")

    with pytest.raises(ValueError, match="must not be empty"):
        generate_podcast_audio("   ", filename=str(tmp_path / "blank.wav"), force_mock=True)

    pcm = generate_mock_pcm(duration_seconds=0.5)
    assert len(pcm) == 24000


def test_extract_pcm_bytes_error_handling() -> None:
    class EmptyResponse:
        candidates: list[Any] = []

    with pytest.raises(RuntimeError, match="no candidates"):
        _extract_pcm_bytes(EmptyResponse())


def test_extract_audio_payload_skips_text_parts() -> None:
    class InlineData:
        data = b"\x00\x01\x02\x03"
        mime_type = "audio/wav"

    class TextPart:
        inline_data = None

    class AudioPart:
        inline_data = InlineData()

    class Content:
        parts = [TextPart(), AudioPart()]

    class Candidate:
        content = Content()

    class Response:
        candidates = [Candidate()]

    payload, mime_type = _extract_audio_payload(Response())
    assert payload == b"\x00\x01\x02\x03"
    assert mime_type == "audio/wav"


def test_generate_podcast_audio_preserves_riff_wav_without_double_wrapping(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(generate_mock_pcm(duration_seconds=0.1))
    wav_bytes = buf.getvalue()

    class FakeInlineData:
        data = wav_bytes
        mime_type = "audio/wav"

    class FakePart:
        inline_data = FakeInlineData()

    class FakeContent:
        parts = [FakePart()]

    class FakeCandidate:
        content = FakeContent()

    class FakeResponse:
        candidates = [FakeCandidate()]

    class FakeModels:
        def generate_content(self, **kwargs: Any) -> FakeResponse:
            return FakeResponse()

    class FakeClient:
        def __init__(self, api_key: str | None = None) -> None:
            self.models = FakeModels()

    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = FakeClient  # type: ignore[attr-defined]
    fake_types = types.ModuleType("google.genai.types")
    for cls_name in (
        "GenerateContentConfig",
        "SpeechConfig",
        "MultiSpeakerVoiceConfig",
        "SpeakerVoiceConfig",
        "VoiceConfig",
        "PrebuiltVoiceConfig",
    ):
        setattr(fake_types, cls_name, lambda **kwargs: kwargs)
    fake_genai.types = fake_types  # type: ignore[attr-defined]
    fake_google = types.ModuleType("google")
    fake_google.genai = fake_genai  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "google", fake_google)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", fake_types)

    out_wav = tmp_path / "live_riff.wav"
    res = generate_podcast_audio(
        "Brenda: Hello!\n\nSam: Hi!",
        filename=str(out_wav),
        force_mock=False,
    )
    assert res["status"] == "success"
    assert res["mode"] == "live"
    assert out_wav.read_bytes() == wav_bytes
    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getframerate() == 24000
        assert wf.getnframes() == 2400


def test_generate_podcast_audio_mock(tmp_path: pathlib.Path) -> None:
    wav_file = tmp_path / "test_podcast.wav"
    res = generate_podcast_audio(
        "Brenda: Hello!\n\nSam: Hi Brenda!",
        filename=str(wav_file),
        force_mock=True,
    )
    assert res["status"] == "success"
    assert res["mode"] == "mock"
    assert pathlib.Path(res["file_path"]).exists()

    with wave.open(res["file_path"], "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getframerate() == 24000
        assert wf.getsampwidth() == 2
        assert wf.getnframes() > 0

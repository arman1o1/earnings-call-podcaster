"""End-to-end tests for the AlphaCast CLI and pipeline."""

from __future__ import annotations

import json
import pathlib

import pytest

from alphacast.cli import build_podcast_script, main, run_alphacast_pipeline


def test_e2e_pipeline_mock(tmp_path: pathlib.Path) -> None:
    out_dir = tmp_path / "alphacast_out"
    res = run_alphacast_pipeline(
        ticker="NVDA",
        quarter="Q3 FY2025",
        force_mock=True,
        skip_audio=False,
        output_dir=str(out_dir),
    )

    assert res["ticker"] == "NVDA"
    assert res["quarter"] == "Q3 FY2025"
    assert pathlib.Path(res["chart_path"]).exists()
    assert pathlib.Path(res["report_path"]).exists()
    assert res["audio_path"] is not None
    assert pathlib.Path(res["audio_path"]).exists()
    assert res["summary"]["metrics"]["eps_actual"] == 0.81

    report_text = pathlib.Path(res["report_path"]).read_text(encoding="utf-8")
    assert "AlphaCast Debrief: NVDA (Q3 FY2025)" in report_text
    assert "Brenda" in report_text
    assert "Sam" in report_text
    assert "EPS Surprise" in report_text


def test_e2e_pipeline_no_audio_non_nvda_ticker(tmp_path: pathlib.Path) -> None:
    out_dir = tmp_path / "aapl_out"
    res = run_alphacast_pipeline(
        ticker="AAPL",
        quarter="Q4 FY2025",
        force_mock=True,
        skip_audio=True,
        output_dir=str(out_dir),
    )

    assert res["ticker"] == "AAPL"
    assert res["audio_path"] is None
    assert pathlib.Path(res["chart_path"]).name == "aapl_chart.png"
    assert pathlib.Path(res["report_path"]).name == "aapl_debrief.md"


def test_build_podcast_script_beat_vs_miss_wording() -> None:
    beat_script = build_podcast_script("NVDA", {"revenue": "$35.08B", "eps_surprise_pct": 8.0})
    assert "beat EPS expectations by 8.0 percent" in beat_script.turns[0].text

    miss_script = build_podcast_script("TEST", {"revenue": "$1.00B", "eps_surprise_pct": -5.2})
    assert "missed EPS expectations by 5.2 percent" in miss_script.turns[0].text
    assert "beat EPS expectations" not in miss_script.turns[0].text


def test_cli_main_json_and_invalid_ticker(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = main(
        [
            "--ticker",
            "NVDA",
            "--mock",
            "--no-audio",
            "--output-dir",
            str(tmp_path),
            "--json",
        ]
    )
    assert exit_code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ticker"] == "NVDA"
    assert payload["audio_path"] is None
    assert pathlib.Path(payload["chart_path"]).exists()
    assert pathlib.Path(payload["report_path"]).exists()

    bad_exit = main(["--ticker", "../../evil", "--mock", "--output-dir", str(tmp_path)])
    assert bad_exit == 2
    assert "not a valid US stock ticker" in capsys.readouterr().err

"""Unit tests for AlphaCast Pydantic v2 schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from alphacast.schemas import (
    BearCase,
    BullCase,
    EarningsMetrics,
    EarningsReportSummary,
    PodcastDialogueTurn,
    PodcastScript,
)


def test_earnings_metrics_validation_and_normalization() -> None:
    metrics = EarningsMetrics(
        ticker=" nvda ",
        quarter="Q3 FY2025",
        revenue="$35.08B",
        eps_actual=0.81,
        eps_estimate=0.75,
        eps_surprise_pct=8.0,
        stock_price="$145.89",
        price_change_pct=2.45,
        guidance_summary="Reaffirmed full year guidance.",
    )
    assert metrics.ticker == "NVDA"
    assert metrics.eps_actual == 0.81
    assert metrics.eps_surprise_pct == 8.0


def test_earnings_metrics_rejects_invalid_ticker() -> None:
    with pytest.raises(ValidationError, match="not a valid US stock ticker"):
        EarningsMetrics(
            ticker="../../evil",
            revenue="$1.00B",
            eps_actual=1.0,
            eps_estimate=0.9,
            eps_surprise_pct=11.1,
            stock_price="$10.00",
            price_change_pct=0.0,
            guidance_summary="N/A",
        )


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), float("-inf")])
def test_earnings_metrics_rejects_non_finite_floats(bad_value: float) -> None:
    with pytest.raises(ValidationError):
        EarningsMetrics(
            ticker="NVDA",
            revenue="$1.00B",
            eps_actual=bad_value,
            eps_estimate=0.9,
            eps_surprise_pct=11.1,
            stock_price="$10.00",
            price_change_pct=0.0,
            guidance_summary="N/A",
        )


def test_podcast_script_tts_prompt_formatting() -> None:
    turns = [
        PodcastDialogueTurn(speaker="Brenda", text="Welcome everyone to the debrief."),
        PodcastDialogueTurn(
            speaker="Sam",
            text="Glad to be here, Brenda. Let's look at the numbers.",
        ),
    ]
    script = PodcastScript(title="Test Episode", ticker="aapl", turns=turns)
    assert script.ticker == "AAPL"
    prompt = script.format_as_tts_prompt()
    assert "Brenda: Welcome everyone to the debrief." in prompt
    assert "Sam: Glad to be here, Brenda. Let's look at the numbers." in prompt


def test_podcast_script_rejects_empty_turns_or_blank_text() -> None:
    with pytest.raises(ValidationError):
        PodcastDialogueTurn(speaker="Brenda", text="   ")
    with pytest.raises(ValidationError):
        PodcastScript(title="Empty", ticker="NVDA", turns=[])


def test_earnings_report_summary_serialization() -> None:
    report = EarningsReportSummary(
        ticker="MSFT",
        quarter="Q1",
        executive_summary="Solid quarter driven by Azure cloud momentum.",
        metrics=EarningsMetrics(
            ticker="MSFT",
            revenue="$65.6B",
            eps_actual=3.30,
            eps_estimate=3.10,
            eps_surprise_pct=6.45,
            stock_price="$420.00",
            price_change_pct=1.8,
            guidance_summary="Cloud growth projected between 28-29%.",
        ),
        bull_case=BullCase(
            analyst_name="Brenda",
            key_catalysts=["Azure AI acceleration", "Office 365 Copilot adoption"],
            topline_growth_highlight="Cloud revenue up 22% YoY",
            bull_thesis="Commercial cloud continues firing on all cylinders.",
        ),
        bear_case=BearCase(
            analyst_name="Sam",
            key_risks=["Massive AI capex spend", "Data center capacity constraints"],
            valuation_headwind="CapEx run-rate exceeding $80B annually",
            bear_thesis="ROI timeline for enterprise generative AI remains unclear.",
        ),
        process_log=["Verified via yfinance", "Grounded via Google Search"],
    )
    json_data = report.model_dump()
    assert json_data["ticker"] == "MSFT"
    assert len(json_data["process_log"]) == 2
    assert json_data["metrics"]["eps_actual"] == 3.30

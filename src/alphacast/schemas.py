"""Pydantic v2 data contracts for AlphaCast earnings reports and podcast scripts."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from alphacast.config import validate_ticker


class EarningsMetrics(BaseModel):
    """Core financial metrics extracted for the earnings quarter."""

    ticker: str = Field(description="Company stock ticker symbol (e.g., 'NVDA').")
    quarter: str = Field(default="Q3", description="Quarter identifier (e.g., 'Q3 2024').")
    revenue: str = Field(description="Reported quarterly revenue (e.g., '$35.08B').")
    eps_actual: float = Field(allow_inf_nan=False, description="Actual EPS reported (e.g., 0.81).")
    eps_estimate: float = Field(
        allow_inf_nan=False, description="Consensus EPS estimate (e.g., 0.75)."
    )
    eps_surprise_pct: float = Field(
        allow_inf_nan=False,
        description="Percentage surprise: ((actual - estimate) / abs(estimate)) * 100.",
    )
    stock_price: str = Field(description="Current stock price formatted, e.g., '$145.89'.")
    price_change_pct: float = Field(
        allow_inf_nan=False, description="Stock price percentage change, e.g., 2.35."
    )
    guidance_summary: str = Field(description="Forward guidance overview or revenue forecast.")

    @field_validator("ticker")
    @classmethod
    def _normalize_ticker(cls, value: str) -> str:
        return validate_ticker(value)


class BullCase(BaseModel):
    """Bullish growth perspective presented by analyst Brenda."""

    analyst_name: str = Field(default="Brenda", description="Name of the bull-case host.")
    key_catalysts: list[str] = Field(
        description="Top 2-3 bullish drivers (e.g., data center demand, TAM expansion)."
    )
    topline_growth_highlight: str = Field(description="Key growth metric or margin achievement.")
    bull_thesis: str = Field(description="2-3 sentence optimistic summary.")


class BearCase(BaseModel):
    """Skeptical valuation & risk perspective presented by analyst Sam."""

    analyst_name: str = Field(default="Sam", description="Name of the bear-case host.")
    key_risks: list[str] = Field(
        description="Top 2-3 risks (e.g., supply bottlenecks, margin deceleration, valuation)."
    )
    valuation_headwind: str = Field(description="Key valuation or macroeconomic multiple concern.")
    bear_thesis: str = Field(description="2-3 sentence skeptic critique.")


class EarningsReportSummary(BaseModel):
    """Comprehensive structured earnings debrief report."""

    title: str = Field(default="AlphaCast Earnings Debrief", description="Title of the briefing.")
    ticker: str = Field(description="Company stock ticker.")
    quarter: str = Field(description="Reported quarter.")
    executive_summary: str = Field(description="Concise 2-sentence executive summary.")
    metrics: EarningsMetrics = Field(description="Parsed numerical metrics.")
    bull_case: BullCase = Field(description="Bull analysis.")
    bear_case: BearCase = Field(description="Bear critique.")
    process_log: list[str] = Field(
        default_factory=list,
        description="Audit provenance log of data sources and callbacks.",
    )

    @field_validator("ticker")
    @classmethod
    def _normalize_ticker(cls, value: str) -> str:
        return validate_ticker(value)


class PodcastDialogueTurn(BaseModel):
    """A single spoken exchange in the podcast debate."""

    speaker: Literal["Brenda", "Sam"] = Field(
        description="The host speaking this line: Brenda (Bull) or Sam (Bear)."
    )
    text: str = Field(
        min_length=1,
        description="Spoken dialogue text. Natural, spoken language without stage directions.",
    )

    @field_validator("text")
    @classmethod
    def _strip_non_empty(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Dialogue turn text must not be empty.")
        return stripped


class PodcastScript(BaseModel):
    """Complete script for the multi-speaker podcast episode."""

    title: str = Field(description="Podcast episode title.")
    ticker: str = Field(description="Covered company ticker.")
    turns: list[PodcastDialogueTurn] = Field(
        min_length=1,
        description="Ordered list of dialogue turns (target 8-10 turns, ~250-300 words).",
    )
    estimated_duration_seconds: int = Field(
        default=120, gt=0, description="Estimated duration in seconds."
    )

    @field_validator("ticker")
    @classmethod
    def _normalize_ticker(cls, value: str) -> str:
        return validate_ticker(value)

    def format_as_tts_prompt(self) -> str:
        """Convert structured turns into the prompt format expected by Gemini multi-speaker TTS."""
        return "\n\n".join(f"{turn.speaker}: {turn.text}" for turn in self.turns)

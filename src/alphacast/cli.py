"""Headless CLI runner for the AlphaCast earnings debrief pipeline."""

from __future__ import annotations

import argparse
import json
import logging
import pathlib
import sys
from collections.abc import Sequence
from typing import Any

from dotenv import find_dotenv, load_dotenv

from alphacast.config import validate_ticker
from alphacast.schemas import (
    BearCase,
    BullCase,
    EarningsMetrics,
    EarningsReportSummary,
    PodcastDialogueTurn,
    PodcastScript,
)
from alphacast.tools.audio_tools import generate_podcast_audio
from alphacast.tools.chart_tools import generate_earnings_chart
from alphacast.tools.financial_tools import get_earnings_metrics
from alphacast.tools.report_tools import format_debrief_markdown, save_debrief_markdown

logger = logging.getLogger(__name__)


def _build_default_perspectives(
    ticker: str, metrics_data: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build default Brenda (Bull) and Sam (Bear) perspectives when absent from fixtures."""
    surprise = float(metrics_data.get("eps_surprise_pct", 0.0))
    direction = "outperformed" if surprise >= 0 else "missed"
    bull_data = {
        "analyst_name": "Brenda",
        "key_catalysts": [
            f"Quarterly revenue reached {metrics_data.get('revenue', 'N/A')}",
            f"EPS {direction} consensus expectations by {abs(surprise):.1f}%",
            "Robust enterprise demand and long-term operating leverage",
        ],
        "topline_growth_highlight": (
            f"Strong execution with {metrics_data.get('stock_price', '$N/A')} market reaction"
        ),
        "bull_thesis": (
            f"{ticker} demonstrated resilient operational discipline this quarter. "
            "Strong structural fundamentals position the company well for sustained secular growth."
        ),
    }
    bear_data = {
        "analyst_name": "Sam",
        "key_risks": [
            "Elevated valuation multiples in a higher-for-longer macro interest rate environment",
            "Customer spending concentration and lengthening enterprise sales cycles",
            "Sequential gross margin pressures and rising operating expenditures",
        ],
        "valuation_headwind": "Rich multiples leave little margin for execution slip-ups",
        "bear_thesis": (
            "While headline numbers draw attention, underlying margin dynamics warrant caution. "
            "At current price levels, future growth is already aggressively priced in."
        ),
    }
    return bull_data, bear_data


def build_podcast_script(ticker: str, metrics_data: dict[str, Any]) -> PodcastScript:
    """Build a validated dual-host debate script reflecting actual beat/miss direction."""
    surprise = float(metrics_data.get("eps_surprise_pct", 0.0))
    revenue = metrics_data.get("revenue", "N/A")

    if surprise >= 0:
        opening_line = (
            f"Welcome to AlphaCast! Today we are dissecting {ticker}'s latest quarterly numbers. "
            f"Sam, they reported revenue of {revenue} and beat EPS expectations by "
            f"{abs(surprise):.1f} percent. The bulls are celebrating!"
        )
        sam_reply = (
            "Hold your horses, Brenda. Yes, the headline beat looks shiny, but look at the "
            "valuation. Trading at current multiples leaves zero room for error if macro "
            "headwinds intensify."
        )
    else:
        opening_line = (
            f"Welcome to AlphaCast! Today we are dissecting {ticker}'s latest quarterly numbers. "
            f"Sam, they reported revenue of {revenue} and missed EPS expectations by "
            f"{abs(surprise):.1f} percent, yet long-term bulls see an attractive entry point."
        )
        sam_reply = (
            "Hold on, Brenda. Missing consensus estimates is a warning sign, and at current "
            "valuation multiples the market leaves zero room for execution slip-ups."
        )

    turns = [
        PodcastDialogueTurn(speaker="Brenda", text=opening_line),
        PodcastDialogueTurn(speaker="Sam", text=sam_reply),
        PodcastDialogueTurn(
            speaker="Brenda",
            text=(
                "Come on, Sam. Look at the structural demand drivers. Topline momentum and "
                "enterprise adoption continue to build a durable moat."
            ),
        ),
        PodcastDialogueTurn(
            speaker="Sam",
            text=(
                "Demand is fine today, Brenda, but customer concentration and margin compression "
                "are real risks. If their largest buyers tap the brakes on capex, this stock "
                "will feel the squeeze."
            ),
        ),
        PodcastDialogueTurn(
            speaker="Brenda",
            text=(
                "Their forward guidance proves the pipeline is as strong as ever. Investors with "
                "a multi-year horizon shouldn't get shaken out by short-term noise."
            ),
        ),
        PodcastDialogueTurn(
            speaker="Sam",
            text=(
                "Fair point on the long term, Brenda, but disciplined capital allocators wait for "
                f"a better margin of safety. That's a wrap on {ticker}. Join us next quarter on "
                "AlphaCast!"
            ),
        ),
    ]
    return PodcastScript(
        title=f"AlphaCast Debate: {ticker} Earnings",
        ticker=ticker,
        turns=turns,
    )


def run_alphacast_pipeline(
    ticker: str,
    quarter: str = "",
    force_mock: bool = False,
    skip_audio: bool = False,
    output_dir: str = "output",
) -> dict[str, Any]:
    """Execute the complete AlphaCast earnings debrief pipeline."""
    ticker_clean = validate_ticker(ticker)
    out_dir = pathlib.Path(output_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Starting AlphaCast earnings debrief pipeline for %s", ticker_clean)

    # 1. Financial metrics ingestion
    metrics_data = get_earnings_metrics(
        ticker=ticker_clean,
        quarter=quarter,
        force_mock=force_mock,
    )

    # 2. Bull & bear perspectives + Pydantic contract validation
    bull_data = metrics_data.get("bull_case")
    bear_data = metrics_data.get("bear_case")
    if not bull_data or not bear_data:
        bull_data, bear_data = _build_default_perspectives(ticker_clean, metrics_data)

    resolved_quarter = str(metrics_data.get("quarter") or quarter or "Latest Quarter")
    process_log = list(
        metrics_data.get("process_log")
        or [f"Sourced via {metrics_data.get('source', 'yfinance')}."]
    )

    summary = EarningsReportSummary(
        ticker=ticker_clean,
        quarter=resolved_quarter,
        executive_summary=(
            f"{ticker_clean} reported {resolved_quarter} revenue of "
            f"{metrics_data.get('revenue', 'N/A')} with an EPS surprise of "
            f"{float(metrics_data.get('eps_surprise_pct', 0.0)):+.2f}%."
        ),
        metrics=EarningsMetrics(
            ticker=ticker_clean,
            quarter=resolved_quarter,
            revenue=str(metrics_data.get("revenue", "$N/A")),
            eps_actual=float(metrics_data.get("eps_actual", 0.0)),
            eps_estimate=float(metrics_data.get("eps_estimate", 0.0)),
            eps_surprise_pct=float(metrics_data.get("eps_surprise_pct", 0.0)),
            stock_price=str(metrics_data.get("stock_price", "$N/A")),
            price_change_pct=float(metrics_data.get("price_change_pct", 0.0)),
            guidance_summary=str(metrics_data.get("guidance_summary", "N/A")),
        ),
        bull_case=BullCase.model_validate(bull_data),
        bear_case=BearCase.model_validate(bear_data),
        process_log=process_log,
    )

    # 3. Generate visual chart
    chart_file = out_dir / f"{ticker_clean.lower()}_chart.png"
    chart_path = generate_earnings_chart(
        ticker=ticker_clean,
        metrics=metrics_data,
        output_path=str(chart_file),
    )

    # 4. Save Markdown debrief report
    md_file = out_dir / f"{ticker_clean.lower()}_debrief.md"
    md_content = format_debrief_markdown(
        ticker=summary.ticker,
        quarter=summary.quarter,
        metrics=summary.metrics.model_dump(),
        bull_case=summary.bull_case.model_dump(),
        bear_case=summary.bear_case.model_dump(),
        process_log=summary.process_log,
    )
    report_path = save_debrief_markdown(filename=str(md_file), content=md_content)

    # 5. Build and optionally synthesize podcast debate
    script = build_podcast_script(ticker_clean, metrics_data)
    audio_path: str | None = None
    audio_mode: str | None = None
    if not skip_audio:
        audio_file = out_dir / f"{ticker_clean.lower()}_podcast.wav"
        audio_res = generate_podcast_audio(
            podcast_script=script.format_as_tts_prompt(),
            filename=str(audio_file),
            force_mock=force_mock,
        )
        audio_path = str(audio_res.get("file_path")) if audio_res.get("file_path") else None
        audio_mode = str(audio_res.get("mode")) if audio_res.get("mode") else None

    return {
        "ticker": summary.ticker,
        "quarter": summary.quarter,
        "metrics": metrics_data,
        "summary": summary.model_dump(),
        "chart_path": chart_path,
        "report_path": report_path,
        "audio_path": audio_path,
        "audio_mode": audio_mode,
    }


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="alphacast",
        description="AlphaCast: Autonomous Financial Earnings Debriefer & Podcast Producer",
    )
    parser.add_argument(
        "--ticker",
        "-t",
        type=str,
        default="NVDA",
        help="US stock ticker symbol (e.g., NVDA, AAPL, BRK.B)",
    )
    parser.add_argument(
        "--quarter",
        "-q",
        type=str,
        default="",
        help="Optional quarter label (e.g., 'Q3 FY2025')",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Use local deterministic mock data fixtures (zero API quota)",
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Skip Gemini TTS audio generation (chart and report only)",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        type=str,
        default="output",
        help="Directory to save generated artifacts (default: output)",
    )
    parser.add_argument(
        "--json",
        dest="json_output",
        action="store_true",
        help="Emit pipeline result summary as JSON to stdout",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose debug logging",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point returning a standard process exit code."""
    load_dotenv(find_dotenv())
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )
    if not args.verbose:
        logging.getLogger("matplotlib").setLevel(logging.WARNING)

    try:
        result = run_alphacast_pipeline(
            ticker=args.ticker,
            quarter=args.quarter,
            force_mock=args.mock,
            skip_audio=args.no_audio,
            output_dir=args.output_dir,
        )
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.json_output:
        print(
            json.dumps(
                {
                    "ticker": result["ticker"],
                    "quarter": result["quarter"],
                    "chart_path": result["chart_path"],
                    "report_path": result["report_path"],
                    "audio_path": result["audio_path"],
                    "audio_mode": result["audio_mode"],
                },
                indent=2,
            )
        )
    else:
        print(f"\n[AlphaCast] Complete for {result['ticker']} ({result['quarter']}):")
        print(f"  Chart:  {result['chart_path']}")
        print(f"  Report: {result['report_path']}")
        if result["audio_path"]:
            print(f"  Audio:  {result['audio_path']} ({result['audio_mode']})")

    return 0


def cli_entrypoint() -> None:
    """Console script entry point registered in pyproject.toml."""
    sys.exit(main())


if __name__ == "__main__":
    cli_entrypoint()

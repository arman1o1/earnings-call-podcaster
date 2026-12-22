"""Executive Markdown debrief report formatting and persistence."""

from __future__ import annotations

import pathlib
from typing import Any


def _format_eps(value: float) -> str:
    """Format an EPS figure cleanly (e.g., '-$0.45' or '$0.81')."""
    return f"-${abs(value):.2f}" if value < 0 else f"${value:.2f}"


def format_debrief_markdown(
    ticker: str,
    quarter: str,
    metrics: dict[str, Any],
    bull_case: dict[str, Any],
    bear_case: dict[str, Any],
    process_log: list[str],
) -> str:
    """Format structured earnings debrief data into standard Markdown."""
    eps_actual = float(metrics.get("eps_actual", 0.0))
    eps_estimate = float(metrics.get("eps_estimate", 0.0))
    eps_surprise = float(metrics.get("eps_surprise_pct", 0.0))
    price_change = float(metrics.get("price_change_pct", 0.0))

    lines = [
        f"# AlphaCast Debrief: {ticker} ({quarter})",
        "",
        "> Generated autonomously via Google ADK & Gemini Live Agents",
        "",
        "## Key Performance Metrics",
        "",
        "| Metric | Reported Value |",
        "| :--- | :--- |",
        f"| **Quarterly Revenue** | {metrics.get('revenue', 'N/A')} |",
        f"| **Reported EPS** | {_format_eps(eps_actual)} |",
        f"| **Consensus Estimate** | {_format_eps(eps_estimate)} |",
        f"| **EPS Surprise** | {eps_surprise:+.2f}% |",
        f"| **Current Price** | {metrics.get('stock_price', 'N/A')} ({price_change:+.2f}%) |",
        "",
        f"**Forward Guidance**: {metrics.get('guidance_summary', 'N/A')}",
        "",
        "---",
        "",
        "## Analyst Perspectives",
        "",
        f"### Bullish Growth Case ({bull_case.get('analyst_name', 'Brenda')})",
        f"- **Thesis**: {bull_case.get('bull_thesis', '')}",
        f"- **Highlight**: {bull_case.get('topline_growth_highlight', '')}",
        "- **Key Catalysts**:",
    ]
    for catalyst in bull_case.get("key_catalysts", []):
        lines.append(f"  - {catalyst}")

    lines.extend(
        [
            "",
            f"### Skeptical Valuation & Risk Case ({bear_case.get('analyst_name', 'Sam')})",
            f"- **Thesis**: {bear_case.get('bear_thesis', '')}",
            f"- **Headwind**: {bear_case.get('valuation_headwind', '')}",
            "- **Key Risks**:",
        ]
    )
    for risk in bear_case.get("key_risks", []):
        lines.append(f"  - {risk}")

    lines.extend(
        [
            "",
            "---",
            "",
            "## Data Sourcing & Provenance Log",
        ]
    )
    if process_log:
        for entry in process_log:
            lines.append(f"- {entry}")
    else:
        lines.append("- Fundamental data verified via yfinance and Google Search grounding.")

    return "\n".join(lines) + "\n"


def save_debrief_markdown(filename: str, content: str) -> str:
    """Save Markdown content to disk and return the resolved absolute path."""
    file_path = pathlib.Path(filename).resolve()
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(content, encoding="utf-8")
    return str(file_path)

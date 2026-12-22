"""Headless Matplotlib dual-panel EPS and price trend chart renderer."""

from __future__ import annotations

import pathlib
from typing import Any

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


def _format_currency(value: float) -> str:
    """Format a dollar value cleanly, placing the minus sign before the dollar symbol."""
    if value < 0:
        return f"-${abs(value):.2f}"
    return f"${value:.2f}"


def generate_earnings_chart(ticker: str, metrics: dict[str, Any], output_path: str) -> str:
    """Generate a dual-panel financial visualization PNG.

    - Panel 1 (Left): EPS Estimate vs. Reported Actual bar chart with surprise % title.
    - Panel 2 (Right): Recent stock price trend line chart (or fallback market reaction card).

    Args:
        ticker: Stock ticker symbol.
        metrics: Dictionary with EPS numbers, price change, and optional historical_prices.
        output_path: Destination PNG file path.

    Returns:
        Absolute path to the created PNG chart.
    """
    out_file = pathlib.Path(output_path).resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)

    fig = Figure(figsize=(11, 4.5), dpi=150)
    FigureCanvasAgg(fig)
    ax1, ax2 = fig.subplots(1, 2)

    fig.patch.set_facecolor("#0e1117")
    for ax in (ax1, ax2):
        ax.set_facecolor("#161b22")
        ax.tick_params(colors="#c9d1d9", labelsize=9)
        for spine in ax.spines.values():
            spine.set_color("#30363d")

    # --- Panel 1: EPS Estimate vs Actual ---
    actual = float(metrics.get("eps_actual", 0.0))
    estimate = float(metrics.get("eps_estimate", 0.0))
    surprise_pct = float(metrics.get("eps_surprise_pct", 0.0))

    categories = ["Consensus\nEstimate", "Reported\nActual"]
    values = [estimate, actual]
    colors = ["#8b949e", "#2ea043" if actual >= estimate else "#da3633"]

    bars = ax1.bar(
        categories,
        values,
        color=colors,
        width=0.45,
        edgecolor="#ffffff",
        linewidth=0.8,
    )
    ax1.axhline(0.0, color="#30363d", linewidth=0.8)

    y_min = min(0.0, min(values))
    y_max = max(0.0, max(values))
    span = max(y_max - y_min, 1.0)
    ax1.set_ylim(y_min - 0.18 * span if y_min < 0 else 0.0, y_max + 0.18 * span)

    for bar in bars:
        height = bar.get_height()
        is_negative = height < 0
        ax1.annotate(
            _format_currency(height),
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, -4 if is_negative else 4),
            textcoords="offset points",
            ha="center",
            va="top" if is_negative else "bottom",
            color="#ffffff",
            fontweight="bold",
            fontsize=10,
        )

    sign = "+" if surprise_pct >= 0 else ""
    ax1.set_title(
        f"{ticker} EPS Performance ({sign}{surprise_pct:.1f}% Surprise)",
        color="#ffffff",
        fontsize=11,
        fontweight="bold",
        pad=12,
    )
    ax1.set_ylabel("Earnings Per Share ($)", color="#c9d1d9", fontsize=9)
    ax1.grid(axis="y", linestyle="--", alpha=0.2, color="#8b949e")

    # --- Panel 2: Recent Price Trend ---
    hist_prices = metrics.get("historical_prices") or []
    if hist_prices:
        dates = [str(p["date"])[-5:] for p in hist_prices]
        closes = [float(p["close"]) for p in hist_prices]
        line_color = "#58a6ff"
        min_close = min(closes)
        baseline = min_close * 0.98 if min_close > 0 else min_close - 1.0

        ax2.plot(dates, closes, marker="o", color=line_color, linewidth=2, markersize=5)
        ax2.fill_between(dates, closes, baseline, color=line_color, alpha=0.15)
        ax2.set_title(
            f"{ticker} 30-Day Price Trend ({metrics.get('stock_price', '')})",
            color="#ffffff",
            fontsize=11,
            fontweight="bold",
            pad=12,
        )
        ax2.set_ylabel("Closing Price ($)", color="#c9d1d9", fontsize=9)
        ax2.tick_params(axis="x", rotation=30)
        ax2.grid(True, linestyle="--", alpha=0.2, color="#8b949e")
    else:
        cur_price = metrics.get("stock_price", "$N/A")
        chg = float(metrics.get("price_change_pct", 0.0))
        ax2.text(
            0.5,
            0.5,
            f"Latest Price: {cur_price}\nDay Change: {chg:+.2f}%",
            color="#ffffff",
            ha="center",
            va="center",
            fontsize=12,
            fontweight="bold",
        )
        ax2.set_title(
            f"{ticker} Market Reaction",
            color="#ffffff",
            fontsize=11,
            fontweight="bold",
        )

    fig.tight_layout()
    fig.savefig(out_file, facecolor=fig.get_facecolor(), edgecolor="none")
    return str(out_file)

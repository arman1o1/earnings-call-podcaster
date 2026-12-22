"""Financial metrics ingestion via yfinance with deterministic offline mock fallback."""

from __future__ import annotations

import json
import logging
import math
from typing import Any

from alphacast.config import get_mock_data_dir, validate_ticker

logger = logging.getLogger(__name__)


def _to_finite_float(value: Any, default: float = 0.0) -> float:
    """Safely convert a value to a finite float, returning default on failure or NaN/Inf."""
    if value is None:
        return default
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return default
    return parsed if math.isfinite(parsed) else default


def _format_revenue(raw_rev: Any) -> str:
    """Format a raw numeric revenue figure into a compact human-readable currency string."""
    val = _to_finite_float(raw_rev, default=0.0)
    if val <= 0.0:
        return "$N/A"
    if val >= 1e9:
        return f"${val / 1e9:.2f}B"
    if val >= 1e6:
        return f"${val / 1e6:.2f}M"
    return f"${val:,.0f}"


def compute_eps_surprise_pct(
    eps_actual: float,
    eps_estimate: float,
    raw_surprise: Any = None,
) -> float:
    """Deterministically compute EPS surprise percentage."""
    if eps_estimate != 0.0:
        return ((eps_actual - eps_estimate) / abs(eps_estimate)) * 100.0
    if raw_surprise is not None:
        parsed = _to_finite_float(raw_surprise, default=0.0)
        return parsed * 100.0 if abs(parsed) <= 1.0 else parsed
    return 0.0


def load_mock_metrics(ticker: str, quarter: str = "") -> dict[str, Any]:
    """Load deterministic mock metrics for testing or offline environments."""
    ticker_clean = validate_ticker(ticker)
    mock_dir = get_mock_data_dir()
    mock_file = mock_dir / f"{ticker_clean.lower()}_q3_sample.json"

    if mock_file.exists():
        with mock_file.open("r", encoding="utf-8") as f:
            data: dict[str, Any] = json.load(f)
        data["ticker"] = ticker_clean
        if quarter:
            data["quarter"] = quarter
        data["source"] = "mock_fixture"
        return data

    # Deterministic generic fallback labeled with the requested ticker (never mislabeled as NVDA)
    return {
        "ticker": ticker_clean,
        "quarter": quarter or "Recent Quarter",
        "revenue": "$10.00B",
        "eps_actual": 1.00,
        "eps_estimate": 0.90,
        "eps_surprise_pct": 11.11,
        "stock_price": "$100.00",
        "price_change_pct": 1.5,
        "guidance_summary": f"{ticker_clean} reaffirmed full-year outlook with steady growth.",
        "historical_prices": [],
        "source": "fallback_default",
    }


def get_earnings_metrics(
    ticker: str,
    quarter: str = "",
    force_mock: bool = False,
) -> dict[str, Any]:
    """Fetch fundamental and earnings metrics via yfinance with offline mock fallback.

    Args:
        ticker: US stock ticker symbol (e.g., 'NVDA', 'AAPL', 'BRK.B').
        quarter: Optional quarter label (e.g., 'Q3 FY2025').
        force_mock: If True, bypasses network calls and loads local mock fixtures.

    Returns:
        Dictionary containing extracted earnings metrics, price change, and historical points.
    """
    ticker_clean = validate_ticker(ticker)

    if force_mock:
        return load_mock_metrics(ticker_clean, quarter=quarter)

    try:
        import yfinance as yf  # Lazy import so offline/mock runs don't require yfinance

        ticker_obj = yf.Ticker(ticker_clean)
        info = ticker_obj.info or {}

        # 1. Price & daily change
        current_price = _to_finite_float(info.get("currentPrice"), default=0.0)
        if current_price == 0.0:
            current_price = _to_finite_float(info.get("regularMarketPrice"), default=0.0)
        prev_close = _to_finite_float(info.get("previousClose"), default=current_price)
        price_change_pct = (
            ((current_price - prev_close) / prev_close * 100.0) if prev_close else 0.0
        )

        # 2. Revenue formatting
        formatted_rev = _format_revenue(info.get("totalRevenue"))

        # 3. EPS actual, estimate, and surprise
        eps_actual = 0.0
        eps_estimate = 0.0
        eps_surprise_pct = 0.0

        try:
            eh = ticker_obj.earnings_history
            if eh is not None and not eh.empty:
                latest = eh.iloc[-1]
                eps_actual = _to_finite_float(latest.get("epsActual"), default=0.0)
                eps_estimate = _to_finite_float(latest.get("epsEstimate"), default=0.0)
                eps_surprise_pct = compute_eps_surprise_pct(
                    eps_actual=eps_actual,
                    eps_estimate=eps_estimate,
                    raw_surprise=latest.get("surprisePercent"),
                )
        except Exception:
            eps_actual = _to_finite_float(info.get("trailingEps"), default=0.0)
            eps_estimate = _to_finite_float(info.get("forwardEps"), default=eps_actual)
            eps_surprise_pct = compute_eps_surprise_pct(eps_actual, eps_estimate)

        # 4. Historical price series for chart
        hist_data: list[dict[str, Any]] = []
        try:
            hist = ticker_obj.history(period="1mo")
            if hist is not None and not hist.empty:
                for idx, row in hist.tail(10).iterrows():
                    date_str = (
                        idx.strftime("%Y-%m-%d") if hasattr(idx, "strftime") else str(idx)[:10]
                    )
                    hist_data.append(
                        {
                            "date": date_str,
                            "close": round(_to_finite_float(row.get("Close"), default=0.0), 2),
                            "volume": int(_to_finite_float(row.get("Volume"), default=0.0)),
                        }
                    )
        except Exception:
            logger.debug(
                "Historical price lookup failed for %s; continuing without series.", ticker_clean
            )

        # 5. Business/guidance summary
        raw_guidance = str(info.get("longBusinessSummary") or "").strip()
        if raw_guidance:
            guidance = raw_guidance[:200] + ("..." if len(raw_guidance) > 200 else "")
        else:
            guidance = f"Guidance reaffirmed for {ticker_clean}."

        return {
            "ticker": ticker_clean,
            "quarter": quarter or "Latest Quarter",
            "revenue": formatted_rev,
            "eps_actual": round(eps_actual, 2),
            "eps_estimate": round(eps_estimate, 2),
            "eps_surprise_pct": round(eps_surprise_pct, 2),
            "stock_price": f"${current_price:.2f}",
            "price_change_pct": round(price_change_pct, 2),
            "guidance_summary": guidance,
            "historical_prices": hist_data,
            "source": "yfinance_live",
        }
    except Exception as exc:
        logger.warning(
            "Live yfinance query failed for %s (%s); falling back to mock metrics.",
            ticker_clean,
            exc,
        )
        return load_mock_metrics(ticker_clean, quarter=quarter)

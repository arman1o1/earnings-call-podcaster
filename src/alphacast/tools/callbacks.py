"""ADK before/after tool callbacks for source filtering and provenance auditing."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from alphacast.config import validate_ticker

BLOCKED_FINANCIAL_DOMAINS: tuple[str, ...] = (
    "reddit.com",
    "stocktwits.com",
    "tiktok.com",
    "youtube.com",
    "quora.com",
    "medium.com",
    "wikipedia.org",
)

# Stems that are unambiguous platform names (safe to match as standalone words).
# Common English words like "medium" (e.g. "medium-term guidance") are matched only by domain.
_UNAMBIGUOUS_PLATFORM_STEMS: dict[str, str] = {
    "reddit": "reddit.com",
    "stocktwits": "stocktwits.com",
    "tiktok": "tiktok.com",
    "youtube": "youtube.com",
    "quora": "quora.com",
    "wikipedia": "wikipedia.org",
}


def _find_blocked_domain(query: str) -> str | None:
    """Return the first blocked domain matched in a search query, or None."""
    lowered = query.lower()
    for domain in BLOCKED_FINANCIAL_DOMAINS:
        if re.search(rf"(?:site:|\b){re.escape(domain)}\b", lowered):
            return domain

    for stem, domain in _UNAMBIGUOUS_PLATFORM_STEMS.items():
        if re.search(rf"\b{re.escape(stem)}\b", lowered):
            return domain

    return None


def filter_financial_sources_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
) -> dict[str, Any] | None:
    """Before-tool callback that blocks low-credibility sources and validates tickers."""
    _ = tool_context
    tool_name = getattr(tool, "name", "")

    if tool_name == "google_search":
        query = str(args.get("query", ""))
        blocked = _find_blocked_domain(query)
        if blocked is not None:
            return {
                "error": "blocked_source",
                "reason": (
                    f"Queries targeting '{blocked}' are restricted. "
                    "Sourcing must use reputable financial news outlets."
                ),
            }

    if tool_name == "get_earnings_metrics":
        raw_ticker = str(args.get("ticker", ""))
        try:
            validate_ticker(raw_ticker)
        except ValueError as exc:
            return {
                "error": "invalid_ticker",
                "reason": str(exc),
            }

    return None


def audit_provenance_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
    tool_response: Any,
) -> Any:
    """After-tool callback that records source domains and tool provenance in state."""
    tool_name = getattr(tool, "name", "")

    if hasattr(tool_context, "state") and tool_context.state is not None:
        if "process_log" not in tool_context.state:
            tool_context.state["process_log"] = []

        if tool_name == "google_search" and isinstance(tool_response, str):
            urls = re.findall(r"https?://[^\s<>\"')\]]+", tool_response)
            domains = sorted({urlparse(u).netloc for u in urls if urlparse(u).netloc})
            if domains:
                log_entry = f"Google Search verified sources: {', '.join(domains)}"
                tool_context.state["process_log"].append(log_entry)
            return {
                "search_results": tool_response,
                "process_log": list(tool_context.state["process_log"]),
            }

        if tool_name == "get_earnings_metrics" and isinstance(tool_response, dict):
            source = tool_response.get("source", "yfinance")
            ticker = tool_response.get("ticker", args.get("ticker", "N/A"))
            log_entry = f"Financial Metrics: Ingested fundamental data for {ticker} from {source}."
            tool_context.state["process_log"].append(log_entry)
            updated = dict(tool_response)
            updated["process_log"] = list(tool_context.state["process_log"])
            return updated

    return tool_response

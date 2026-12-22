"""AlphaCast: Autonomous Financial Earnings Call Debriefer and Podcast Producer."""

from alphacast.schemas import (
    BearCase,
    BullCase,
    EarningsMetrics,
    EarningsReportSummary,
    PodcastDialogueTurn,
    PodcastScript,
)

__version__ = "0.2.0"

__all__ = [
    "BearCase",
    "BullCase",
    "EarningsMetrics",
    "EarningsReportSummary",
    "PodcastDialogueTurn",
    "PodcastScript",
    "__version__",
]

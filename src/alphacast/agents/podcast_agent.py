"""Podcast producer ADK specialist agent."""

from __future__ import annotations

from typing import Any

from alphacast.config import get_podcast_model
from alphacast.tools.audio_tools import generate_podcast_audio

PODCAST_AGENT_INSTRUCTION = """
You are a specialized Financial Audio Podcast Specialist. Your sole responsibility
is to receive a structured dialogue script between Brenda (Bull analyst) and Sam (Bear skeptic)
and convert it into a dual-speaker WAV audio file using the `generate_podcast_audio` tool.

Required Workflow:
1. Receive the debate script text.
2. Immediately call `generate_podcast_audio` passing the complete conversation.
3. Report the generated audio file path and status back to the coordinator.
"""


def create_podcast_agent(model: str | None = None) -> Any:
    """Instantiate the Google ADK podcast producer sub-agent."""
    from google.adk.agents import Agent

    return Agent(
        name="podcast_producer_agent",
        model=model or get_podcast_model(),
        instruction=PODCAST_AGENT_INSTRUCTION,
        tools=[generate_podcast_audio],
    )

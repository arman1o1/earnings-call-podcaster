"""Standard Google ADK Web entry point for AlphaCast."""

from __future__ import annotations

import pathlib
import sys

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv())

# Allow `adk web` to run directly from a repository checkout without an editable install.
_SRC_DIR = pathlib.Path(__file__).resolve().parent / "src"
if _SRC_DIR.exists() and str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from alphacast.agents.root_agent import create_root_agent  # noqa: E402

root_agent = create_root_agent()
agent = root_agent

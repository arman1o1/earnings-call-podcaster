# AlphaCast: Autonomous Financial Earnings Call Debriefer

[![CI](https://github.com/arman1o1/earnings-call-podcaster/actions/workflows/ci.yml/badge.svg)](https://github.com/arman1o1/earnings-call-podcaster/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

AlphaCast is an autonomous financial research and multi-speaker audio production system built with Google ADK (Agent Development Kit) and Gemini models. It extracts quarterly corporate earnings performance, grounds reports using Yahoo Finance metrics and news searches, validates data contracts with Pydantic v2, and produces an executive briefing package consisting of a Markdown report, a Matplotlib performance chart, and a synthesized two-speaker debate podcast featuring Brenda (bull-case analyst) and Sam (bear-case skeptic).

## Architecture

AlphaCast uses a hierarchical coordinator-specialist agent architecture:

```text
                    +------------------------+
                    |    Root Coordinator    |
                    |   (AlphaCast Agent)    |
                    +-----------+------------+
                                |
        +-----------------------+-----------------------+
        |                                               |
        v                                               v
+------------------------------+        +------------------------------+
|  Financial Research & Charts |        |    Podcast Producer Agent    |
|     (Tools & Callbacks)      |        |    (AgentTool Specialist)    |
+------------------------------+        +------------------------------+
| * yfinance stock & EPS tools |        | * Dual-host debate script    |
| * Google Search news tool    |        | * Brenda (Bull / Kore)       |
| * Domain-filter callbacks    |        | * Sam (Bear / Puck)          |
| * Pydantic v2 data schemas   |        | * Gemini multi-speaker WAV   |
+------------------------------+        +------------------------------+
```

## Project Structure

```text
earnings-call-podcaster/
├── .github/workflows/
│   └── ci.yml                       # Ruff, mypy, and pytest CI across Python 3.10-3.12
├── src/alphacast/
│   ├── agents/
│   │   ├── podcast_agent.py         # Specialist sub-agent for multi-speaker TTS audio
│   │   └── root_agent.py            # Root coordinator managing research, charting, and debriefing
│   ├── tools/
│   │   ├── audio_tools.py           # 24 kHz WAV serializer and lazy Gemini TTS caller
│   │   ├── callbacks.py             # ADK before/after tool interceptors for source validation
│   │   ├── chart_tools.py           # Headless Matplotlib EPS comparison and price trend renderer
│   │   ├── financial_tools.py       # yfinance metric extractor with offline mock fallback
│   │   └── report_tools.py          # Executive Markdown report formatter and persistence
│   ├── cli.py                       # Headless CLI runner (`alphacast`)
│   ├── config.py                    # Ticker validation and model environment overrides
│   └── schemas.py                   # Pydantic v2 data contracts
├── mock_data/
│   └── nvda_q3_sample.json          # Deterministic mock fixture for offline testing
├── tests/
│   ├── test_schemas.py              # Pydantic schema validation tests
│   ├── test_tools.py                # Tools, chart, audio, and callback unit tests
│   ├── test_e2e_cli.py              # End-to-end CLI pipeline integration tests
│   └── live_gemini_review.py        # Opt-in live Gemini API & TTS verification script
├── agent.py                         # Standard Google ADK Web entry point
├── pyproject.toml                   # Packaging, dependencies, Ruff, mypy, and pytest config
├── LICENSE                          # MIT License
├── .env.example                     # Environment variable template
└── README.md
```

## Setup

1. **Clone the repository**:
   ```bash
   git clone https://github.com/arman1o1/earnings-call-podcaster.git
   cd earnings-call-podcaster
   ```

2. **Create a virtual environment and install**:
   ```bash
   uv venv
   source .venv/bin/activate  # On Windows PowerShell: .venv\Scripts\Activate.ps1
   uv pip install -e ".[dev]"
   ```
   *(Standard `python -m venv .venv` and `pip install -e ".[dev]"` also work.)*

3. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```
   Set `GEMINI_API_KEY` in `.env` for live Gemini LLM and TTS calls. Optionally override model IDs with `ALPHACAST_ROOT_MODEL`, `ALPHACAST_PODCAST_MODEL`, and `ALPHACAST_TTS_MODEL`.

## Usage

### 1. Headless CLI Runner

```bash
# Run with live Yahoo Finance and Gemini TTS for NVDA
alphacast --ticker NVDA

# Run offline using deterministic mock fixtures (zero API quota consumption)
alphacast --ticker NVDA --mock

# Run without audio generation (chart and report only)
alphacast --ticker AAPL --mock --no-audio

# Emit structured JSON summary and write to a custom directory
alphacast --ticker NVDA --mock --output-dir my_reports --json
```

Generated artifacts are saved in the output directory:
- `{ticker}_debrief.md`: Structured executive debrief report
- `{ticker}_chart.png`: Dual-pane EPS surprise and price trend chart
- `{ticker}_podcast.wav`: 24 kHz 16-bit mono dual-speaker podcast audio

### 2. Interactive Voice Agent (ADK Web)

```bash
adk web --host 0.0.0.0 --port 8005
```

Open `http://localhost:8005` in your browser to speak directly with AlphaCast.

## Development & Testing

```bash
# Lint and format check
ruff check src tests agent.py
ruff format --check src tests agent.py

# Static type checking
mypy src/alphacast

# Automated offline test suite
pytest tests/ -v --cov=alphacast
```

To run the opt-in live Gemini API and TTS verification (requires `GEMINI_API_KEY`):

```bash
python tests/live_gemini_review.py
```

## License

MIT License. See [LICENSE](LICENSE) for details.

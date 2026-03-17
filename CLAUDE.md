# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Environment Setup

```bash
source venv/bin/activate          # activate Python 3.12 virtual environment
pip install -r requirements.txt   # install delta packages (apscheduler, langchain-ollama, etc.)
```

External services needed before running:
```bash
# Qdrant (vector database)
docker run -d --name qdrant -p 6333:6333 -v $(pwd)/data/qdrant_storage:/qdrant/storage qdrant/qdrant

# Ollama (local LLM)
ollama serve &
ollama pull qwen2.5:32b
```

## Commands

```bash
python main.py run --race "Australia"          # full pipeline
python main.py run --race "Australia" --publish  # full pipeline + Notion
python main.py scrape                          # collect articles only
python main.py analyze --days 7               # analyze Qdrant data, print JSON
python main.py report --race "Australia"      # generate + save report
python main.py publish --race "Australia"     # generate + publish to Notion
python main.py schedule                       # start blocking cron scheduler
python main.py search "Ferrari floor upgrade" # semantic search
```

## Architecture

**Data flow:** Sources → Research Agent → Scraper → Extraction Agent → Qdrant → Analysis Agent → Report Agent → Notion

**Agents** (all LangGraph `StateGraph`):
- `agents/research_agent.py` — discovers new URLs across all sources, deduplicates via SHA256 hash in `data/seen_urls.json` and Qdrant check
- `agents/extraction_agent.py` — fetches full articles (newspaper3k → BS4 fallback), runs LLM JSON extraction, stores to Qdrant
- `agents/analysis_agent.py` — retrieves past-week articles from Qdrant, builds condensed context, runs collective LLM analysis
- `agents/report_agent.py` — converts structured analysis dict into the formatted paddock intelligence report

**Source Registry** (`scraper/source_registry.py`): 34 sources across categories `official | journalism | technical | team | driver | specialist`. RSS where available, HTML scrape fallback.

**Scheduler** (`scheduler/weekly_job.py`): APScheduler with IST (`Asia/Kolkata`) cron triggers. State persisted in `data/scheduler_state.json`.

India Timing Rule:
- Americas races (Miami, Canada, USA, Mexico, Brazil, Las Vegas): Friday collection is skipped, caught up Saturday
- Late-finish Americas races (all except Las Vegas): Sunday post-race collection moved to Monday 05:00 IST

## Key Technology Choices

| Purpose | Library |
|---|---|
| Agent orchestration | LangGraph `StateGraph` |
| Local LLM | `langchain_ollama.ChatOllama` (qwen2.5:32b default) |
| Vector store | Qdrant via `qdrant_client` |
| Embeddings | `sentence_transformers` all-MiniLM-L6-v2 (dim=384) |
| Article extraction | `newspaper` (newspaper3k) → BS4 fallback |
| RSS parsing | `feedparser` |
| Notion publish | `notion_client` |
| Scheduler | `APScheduler` blocking scheduler |
| CLI | `typer` |

## Configuration

All config via `.env` (copy `.env.example`). Loaded into `config/settings.py` as a `Settings` dataclass — import `from config.settings import settings`.

The F1 2026 calendar with IST race times and Americas flags lives in `config/settings.py` as `F1_2026_CALENDAR: list[RaceWeekend]`.

## Common Gotchas

- `lxml-html-clean` must be installed alongside `newspaper3k` on lxml>=5.x (already in `requirements.txt`)
- Qdrant must be running before any database operations — `ensure_collection()` is called lazily
- If Notion env vars are missing, publish silently skips (no crash) — check `settings.notion_configured`
- LLM calls use `format="json"` mode; extraction results are parsed with a regex fallback in case of minor formatting issues

# F1 Intelligence Agent — Implementation Plan

## Data Flow

```
Sources (30+) → Research Agent → URL Queue
URL Queue → Scraper → Raw Articles (data/articles/)
Raw Articles → Extraction Agent → Structured JSON + Embeddings → Qdrant
                                                                    ↓
                                            Analysis Agent ← Qdrant (weekly query)
                                                   ↓
                                            Report Agent → Formatted Report
                                                   ↓
                                            Notion Publisher → Notion Page
```

## Schedule Logic

```
Friday 22:00 IST:
  - If NOT Americas race: collect FP1/FP2 articles
  - If Americas race: skip (set flag americas_friday_skipped=True)

Saturday 22:00 IST:
  - Collect FP3/Qualifying articles
  - If americas_friday_skipped: also pull FP1/FP2 content now

Sunday 22:00 IST:
  - Collect post-race articles
  - Exception: Americas late-finish races (Miami, Canada, USA, Mexico, Brazil) → skip, run at Mon 05:00 IST instead
  - Las Vegas race finishes ~03:30 IST Sunday, so 22:00 IST Sunday is fine

Monday 05:00 IST:
  - Americas races only: collect post-race articles

Monday 08:00 IST:
  - Run analysis on all articles from the past week
  - Generate race weekend report
  - Publish to Notion
```

## Americas Flag Logic

```python
AMERICAS_LATE_RACES = ["Miami", "Canada", "USA", "Mexico", "Brazil"]
# Las Vegas excluded — race at 01:30 Sun IST, so post-race content available by 22:00 Sun IST
```

## Files to Create (17 files)

### Phase 1 — Foundation
1. `config/settings.py` — Pydantic settings, F1 2026 calendar with IST + Americas flag
2. `.env.example` — template for all env vars
3. `utils/logger.py` — structured logging with rich

### Phase 2 — Sources & Scraping
4. `scraper/source_registry.py` — 30+ sources (RSS + scrape URLs), by category
5. `scraper/news_scraper.py` — URL discovery, RSS parsing, deduplication via URL hash JSON
6. `scraper/article_extractor.py` — newspaper4k primary, BS4 fallback, save to data/articles/

### Phase 3 — Database
7. `database/embedding_engine.py` — sentence-transformers all-MiniLM-L6-v2
8. `database/vector_store.py` — Qdrant CRUD, semantic search, dedup check

### Phase 4 — Agents (LangGraph StateGraph each)
9. `agents/research_agent.py` — iterates sources → discovers URLs → filters dupes → queues
10. `agents/extraction_agent.py` — per article: fetch → extract → LLM JSON → store to Qdrant
11. `agents/analysis_agent.py` — retrieves past-week articles from Qdrant → LLM collective analysis
12. `agents/report_agent.py` — analysis output → formatted paddock intelligence report

### Phase 5 — Delivery & Scheduler
13. `delivery/notion_publisher.py` — Notion API, creates page with heading blocks, graceful if unconfigured
14. `scheduler/weekly_job.py` — APScheduler cron jobs (Fri/Sat/Sun collection + Mon report), Americas logic

### Phase 6 — Entry Points & Docs
15. `main.py` — Typer CLI: `run`, `scrape`, `analyze`, `report`, `publish`
16. `requirements.txt` — delta packages to pip install
17. `README.md` — full setup: Qdrant Docker, Ollama, Notion integration, env vars, running

## Source Registry (30+ sources)

| Category | Sources |
|---|---|
| Official | Formula1.com RSS, FIA.com |
| Major Journalism | Motorsport.com, Autosport, RaceFans, The Race, PlanetF1, ESPN F1, BBC Sport F1, GP Blog |
| Technical | ScarbsTech, WTF1, F1Technical, Crash.net, Pitpass |
| Team Pages | Mercedes, Ferrari, McLaren, Red Bull, Williams, Haas, Aston Martin, Alpine, RB (Visa Cash App), Sauber/Audi, Cadillac |
| Specialist | F1i.com, Motorsport Week, Inside F1 |
| Driver news | Google News RSS for Verstappen, Hamilton, Norris, Leclerc, Sainz, Russell, Alonso, Piastri |

## Key Technical Decisions

- **LangGraph StateGraph** for each agent — nodes + edges, not bare chains
- **newspaper4k** (Python 3.10+ fork of newspaper3k) — primary extractor
- **APScheduler** — in-process scheduler with cron triggers (IST timezone)
- **URL deduplication** — SHA256 hash stored in `data/seen_urls.json`
- **Qdrant** — single collection `f1_articles`, metadata filters for date range queries
- **LLM calls** — use `langchain_ollama` ChatOllama with structured output (JSON mode)
- **Notion** — Python `notion-client` library, block-based page creation

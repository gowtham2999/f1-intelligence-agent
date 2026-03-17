# F1 Paddock Intelligence Agent

An autonomous AI agent that monitors 30+ Formula 1 sources, extracts structured insights, and generates weekly paddock intelligence reports — published to Notion.

---

## Architecture

```
Sources (30+)
    │
    ▼
Research Agent (LangGraph)
    │  discovers new URLs, deduplicates
    ▼
Extraction Agent (LangGraph)
    │  newspaper3k → BS4 fallback → LLM JSON extraction
    ▼
Qdrant Vector Store
    │  embeddings + metadata (team tags, upgrades, quotes…)
    ▼
Analysis Agent (LangGraph)
    │  retrieves past-week articles → collective LLM analysis
    ▼
Report Agent (LangGraph)
    │  formats structured analysis into paddock report
    ▼
Notion Publisher
```

**Scheduler (IST — India Standard Time):**
| Time | Job |
|---|---|
| Fri 22:00 | Article collection (skipped for Americas races) |
| Sat 22:00 | Article collection + Americas FP1/FP2 catch-up |
| Sun 22:00 | Post-race collection (skipped for Americas late-finish races) |
| Mon 05:00 | Americas late-finish post-race collection |
| Mon 08:00 | Report generation + Notion publish |

---

## Prerequisites

- Ubuntu Linux
- Python 3.10+
- Docker (for Qdrant)
- [Ollama](https://ollama.com/)

---

## 1. Install Dependencies

```bash
cd /path/to/f1-agent
source venv/bin/activate          # activate the existing venv
pip install -r requirements.txt   # installs delta packages
```

---

## 2. Start Qdrant

```bash
docker run -d \
  --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v $(pwd)/data/qdrant_storage:/qdrant/storage \
  qdrant/qdrant
```

Verify it's running: open http://localhost:6333/dashboard in your browser.

---

## 3. Install and Start Ollama

```bash
# Install Ollama
curl -fsSL https://ollama.com/install.sh | sh

# Start the Ollama server (runs in background)
ollama serve &

# Pull the primary model (32b — requires ~20 GB RAM)
ollama pull qwen2.5:32b

# Optional: pull the 72b model (requires ~45 GB RAM)
ollama pull qwen2.5:72b
```

---

## 4. Set Up Notion Integration

### Step 1 — Create a Notion Integration

1. Go to https://www.notion.so/my-integrations
2. Click **"New integration"**
3. Give it a name (e.g. "F1 Intelligence Agent")
4. Set **"Associated workspace"** to your workspace
5. Under **"Capabilities"**, enable: **Read content**, **Insert content**, **Update content**
6. Click **"Save"** and copy the **Internal Integration Secret** (starts with `secret_...`)

### Step 2 — Create a Notion Database

1. In Notion, create a new page (e.g. "F1 Intelligence Reports")
2. Add a **Database — Full page** block inside it
3. The database should have at minimum a **Title** property (it does by default)
4. Click **"Share"** (top right of the database page)
5. Under **"Invite"**, search for your integration name and click **"Invite"**
6. Copy the **Database ID** from the URL:
   ```
   https://www.notion.so/your-workspace/DATABASE_ID_HERE?v=...
   ```
   The database ID is the 32-character hex string between the last `/` and `?`.

### Step 3 — Add to .env

```bash
NOTION_API_KEY=secret_xxxx...
NOTION_DATABASE_ID=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

---

## 5. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env`:

```env
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:32b           # or qwen2.5:72b

QDRANT_HOST=localhost
QDRANT_PORT=6333
QDRANT_COLLECTION=f1_articles

NOTION_API_KEY=secret_...
NOTION_DATABASE_ID=...

EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

---

## 6. Run the Agent

### Full pipeline (once)

```bash
python main.py run --race "Australia"
```

Add `--publish` to also send to Notion:

```bash
python main.py run --race "Australia" --publish
```

### Individual steps

```bash
# Scrape and store articles only
python main.py scrape

# Run analysis on existing data
python main.py analyze --days 7

# Generate report (prints + saves to data/report_YYYY-MM-DD.md)
python main.py report --race "Australia"

# Publish most recent analysis to Notion
python main.py publish --race "Australia"

# Semantic search
python main.py search "Ferrari floor upgrade"
python main.py search "strategy undercut Red Bull" --top-k 10
```

### Start the weekly scheduler

```bash
python main.py schedule
```

This runs indefinitely, executing jobs on the IST cron schedule. Run it with `nohup` or as a systemd service for production use.

---

## 7. Run as a systemd Service (optional)

Create `/etc/systemd/system/f1-agent.service`:

```ini
[Unit]
Description=F1 Paddock Intelligence Agent Scheduler
After=network.target

[Service]
Type=simple
User=YOUR_USERNAME
WorkingDirectory=/path/to/f1-agent
ExecStart=/path/to/f1-agent/venv/bin/python main.py schedule
Restart=on-failure
RestartSec=30

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable f1-agent
sudo systemctl start f1-agent
sudo journalctl -u f1-agent -f   # follow logs
```

---

## Adding New Sources

Edit `scraper/source_registry.py` — add a dict to `SOURCE_REGISTRY`:

```python
{
    "name": "My New Source",
    "url": "https://example.com/f1/",
    "feed_url": "https://example.com/f1/rss",   # None if no RSS
    "category": "journalism",                    # official|journalism|technical|team|driver|specialist
    "tags": ["f1"],
}
```

Or at runtime:

```python
from scraper.source_registry import add_source
add_source({"name": "...", "url": "...", "category": "..."})
```

---

## Data & Logs

| Path | Contents |
|---|---|
| `data/articles/` | Raw extracted articles (JSON) |
| `data/seen_urls.json` | Deduplication URL hash set |
| `data/scheduler_state.json` | Americas timing rule state |
| `data/report_YYYY-MM-DD.md` | Generated reports |
| `data/f1_agent.log` | Full debug log |
| `data/qdrant_storage/` | Qdrant persistent storage (if using Docker volume mount) |

---

## Future Extensions

The modular architecture supports adding new agents:

- `agents/upgrade_tracker.py` — track specific technical changes per team race-by-race
- `agents/strategy_predictor.py` — predict strategy based on tyre data and circuit characteristics
- `agents/performance_model.py` — build a quantitative performance model from lap time data
- `agents/championship_simulator.py` — probability simulator for championship outcomes

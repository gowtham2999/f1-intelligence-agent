"""
Test harness for F1 Intelligence Agent.

Run individual component tests to validate the setup before running the full pipeline.

Usage:
  python test_main.py qdrant          # test Qdrant connection
  python test_main.py ollama          # test Ollama LLM connection
  python test_main.py embed           # test embedding engine
  python test_main.py sources         # test 3 RSS feeds, print discovered URLs
  python test_main.py extract         # scrape + extract 2 articles
  python test_main.py llm-extract     # run LLM extraction on 1 article
  python test_main.py mini-pipeline   # end-to-end with 3 articles (no Notion publish)
  python test_main.py all             # run all tests in sequence
"""

from __future__ import annotations

import json
import sys

import typer

app = typer.Typer(help="F1 Agent Test Suite", add_completion=False)

# ── Test sources (fast, reliable RSS feeds only) ──────────────────────────────
TEST_SOURCES = [
    {
        "name": "RaceFans",
        "url": "https://www.racefans.net",
        "feed_url": "https://www.racefans.net/feed/",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "BBC Sport F1",
        "url": "https://www.bbc.com/sport/formula1",
        "feed_url": "https://feeds.bbci.co.uk/sport/formula1/rss.xml",
        "category": "journalism",
        "tags": ["f1"],
    },
    {
        "name": "WTF1",
        "url": "https://wtf1.com",
        "feed_url": "https://wtf1.com/feed/",
        "category": "journalism",
        "tags": ["f1"],
    },
]

MAX_ARTICLES = 3  # hard cap for all test runs


def _ok(msg: str) -> None:
    typer.echo(typer.style(f"  ✓ {msg}", fg=typer.colors.GREEN))


def _fail(msg: str) -> None:
    typer.echo(typer.style(f"  ✗ {msg}", fg=typer.colors.RED))


def _info(msg: str) -> None:
    typer.echo(f"  → {msg}")


# ── Individual tests ──────────────────────────────────────────────────────────

@app.command()
def qdrant() -> None:
    """Test Qdrant connection and collection creation."""
    typer.echo("\n[1/6] Testing Qdrant connection...")
    try:
        from qdrant_client import QdrantClient
        from config.settings import settings

        client = QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)
        collections = client.get_collections().collections
        _ok(f"Connected to Qdrant at {settings.qdrant_host}:{settings.qdrant_port}")
        _info(f"Existing collections: {[c.name for c in collections] or 'none'}")

        from database.vector_store import ensure_collection
        ensure_collection()
        _ok(f"Collection '{settings.qdrant_collection}' ready")
    except Exception as exc:
        _fail(f"Qdrant error: {exc}")
        _info("Is Qdrant running? Try: docker run -d --name qdrant -p 6333:6333 qdrant/qdrant")
        raise typer.Exit(1)


@app.command()
def ollama() -> None:
    """Test Ollama connection and model availability."""
    typer.echo("\n[2/6] Testing Ollama connection...")
    try:
        from config.settings import settings
        from langchain_ollama import ChatOllama
        from langchain_core.messages import HumanMessage

        _info(f"Connecting to {settings.ollama_base_url} with model {settings.ollama_model}")
        llm = ChatOllama(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            temperature=0,
        )
        response = llm.invoke([HumanMessage(content="Reply with exactly: OLLAMA_OK")])
        reply = response.content.strip()
        _ok(f"Ollama responded: {reply[:80]}")
    except Exception as exc:
        _fail(f"Ollama error: {exc}")
        _info("Is Ollama running? Try: ollama serve")
        _info(f"Is the model pulled? Try: ollama pull {settings.ollama_model}")
        raise typer.Exit(1)


@app.command()
def embed() -> None:
    """Test embedding engine (sentence-transformers)."""
    typer.echo("\n[3/6] Testing embedding engine...")
    try:
        from database.embedding_engine import embed_text, embed_texts
        from config.settings import settings

        _info(f"Loading model: {settings.embedding_model}")
        vec = embed_text("Formula 1 car upgrade test")
        _ok(f"Single embed: vector dim={len(vec)}, first values={vec[:3]}")

        vecs = embed_texts(["Ferrari upgrade", "Red Bull strategy"])
        _ok(f"Batch embed: {len(vecs)} vectors, dim={len(vecs[0])}")
    except Exception as exc:
        _fail(f"Embedding error: {exc}")
        raise typer.Exit(1)


@app.command()
def sources() -> None:
    """Test RSS feed fetching from 3 test sources."""
    typer.echo("\n[4/6] Testing source RSS feeds...")
    from scraper.news_scraper import _parse_rss_feed

    total = 0
    for src in TEST_SOURCES:
        feed_url = src["feed_url"]
        articles = _parse_rss_feed(feed_url, src["name"])
        if articles:
            _ok(f"{src['name']}: {len(articles)} articles found")
            _info(f"   Latest: {articles[0]['title'][:70]}")
            total += len(articles)
        else:
            typer.echo(typer.style(f"  ! {src['name']}: 0 articles (feed may be down)", fg=typer.colors.YELLOW))

    _info(f"Total: {total} articles across {len(TEST_SOURCES)} test sources")


@app.command()
def extract() -> None:
    """Fetch and extract full text from 2 articles (no LLM)."""
    typer.echo("\n[5/6] Testing article extraction...")
    from scraper.news_scraper import _parse_rss_feed
    from scraper.article_extractor import extract_article

    # Get a couple of URLs from RaceFans
    stubs = _parse_rss_feed(TEST_SOURCES[0]["feed_url"], TEST_SOURCES[0]["name"])
    if not stubs:
        _fail("Could not fetch any URLs from RaceFans RSS")
        raise typer.Exit(1)

    stubs = stubs[:2]
    for stub in stubs:
        _info(f"Extracting: {stub['url']}")
        article = extract_article(stub)
        if article:
            words = len(article["article_text"].split())
            _ok(f"'{article['title'][:60]}' — {words} words via {article['extraction_method']}")
        else:
            typer.echo(typer.style(f"  ! Could not extract: {stub['url']}", fg=typer.colors.YELLOW))


@app.command(name="llm-extract")
def llm_extract() -> None:
    """Run LLM extraction on 1 article and print structured JSON."""
    typer.echo("\n[6/6] Testing LLM extraction on 1 article...")
    from scraper.news_scraper import _parse_rss_feed
    from scraper.article_extractor import extract_article
    from langchain_ollama import ChatOllama
    from langchain_core.messages import HumanMessage, SystemMessage
    from config.settings import settings
    import json, re

    stubs = _parse_rss_feed(TEST_SOURCES[0]["feed_url"], TEST_SOURCES[0]["name"])
    if not stubs:
        _fail("No articles to test with")
        raise typer.Exit(1)

    article = None
    for stub in stubs[:5]:
        article = extract_article(stub)
        if article:
            break

    if not article:
        _fail("Article extraction failed")
        raise typer.Exit(1)

    _ok(f"Article: {article['title'][:70]}")
    _info("Running LLM extraction (this may take 30-60 seconds)...")

    llm = ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.1,
        format="json",
    )

    system = """You are an F1 analyst. Extract from the article and return ONLY valid JSON:
{
  "team_names": [],
  "technical_upgrades": [],
  "driver_quotes": [],
  "performance_insights": [],
  "strategy_signals": [],
  "regulatory_changes": []
}"""
    prompt = f"Title: {article['title']}\n\n{article['article_text'][:3000]}"

    try:
        response = llm.invoke([SystemMessage(content=system), HumanMessage(content=prompt)])
        try:
            parsed = json.loads(response.content)
        except Exception:
            match = re.search(r"\{.*\}", response.content, re.DOTALL)
            parsed = json.loads(match.group()) if match else {}

        _ok("LLM extraction successful. Result:")
        typer.echo(json.dumps(parsed, indent=2))
    except Exception as exc:
        _fail(f"LLM error: {exc}")
        raise typer.Exit(1)


@app.command(name="mini-pipeline")
def mini_pipeline() -> None:
    """
    End-to-end mini pipeline: 3 test sources, max 3 articles, generate report.
    Skips Notion publish. Saves report to data/test_report.md.
    """
    typer.echo("\n=== Mini Pipeline Test (3 sources, max 3 articles) ===\n")

    # ── Step 1: discover URLs ────────────────────────────────────────────────
    typer.echo("Step 1: Discovering articles from test sources...")
    from scraper.news_scraper import _parse_rss_feed, _url_hash, _load_seen_urls

    seen = _load_seen_urls()
    stubs = []
    for src in TEST_SOURCES:
        articles = _parse_rss_feed(src["feed_url"], src["name"])
        for a in articles:
            if _url_hash(a["url"]) not in seen:
                stubs.append(a)
            if len(stubs) >= MAX_ARTICLES:
                break
        if len(stubs) >= MAX_ARTICLES:
            break

    _ok(f"Found {len(stubs)} new articles (capped at {MAX_ARTICLES})")
    for s in stubs:
        _info(f"  {s['source']}: {s['title'][:60]}")

    if not stubs:
        typer.echo(typer.style(
            "  ! No new articles found (all already seen). "
            "Delete data/seen_urls.json to reset.", fg=typer.colors.YELLOW
        ))

    # ── Step 2: extract ──────────────────────────────────────────────────────
    typer.echo("\nStep 2: Extracting article content...")
    from scraper.article_extractor import extract_article

    articles = []
    for stub in stubs:
        art = extract_article(stub)
        if art:
            articles.append(art)
            _ok(f"Extracted: {art['title'][:60]} ({len(art['article_text'].split())} words)")

    if not articles:
        _fail("No articles extracted. Cannot continue.")
        raise typer.Exit(1)

    # ── Step 3: LLM extraction + store ──────────────────────────────────────
    typer.echo("\nStep 3: LLM extraction + storing to Qdrant...")
    _info("This may take 1-3 minutes depending on your hardware...")

    # Call node functions directly — skip fetch_articles which would re-download
    from agents.extraction_agent import llm_extract, store_to_qdrant, ExtractionState
    from database.vector_store import ensure_collection

    ensure_collection()
    state: ExtractionState = {
        "article_stubs": [],
        "extracted_articles": articles,
        "stored_count": 0,
    }
    state = llm_extract(state)
    state = store_to_qdrant(state)
    _ok(f"Stored {state['stored_count']} articles in Qdrant")

    # ── Step 4: analysis ─────────────────────────────────────────────────────
    typer.echo("\nStep 4: Running analysis agent...")
    _info("This may take 2-5 minutes...")

    from agents.analysis_agent import run_analysis_agent
    analysis = run_analysis_agent(lookback_days=1)  # last 24h for test
    _ok("Analysis complete")
    _info("Sample — race context: " + str(analysis.get("race_context_summary", "N/A"))[:100])

    # ── Step 5: report ───────────────────────────────────────────────────────
    typer.echo("\nStep 5: Generating report...")
    from agents.report_agent import run_report_agent
    from config.settings import settings

    report = run_report_agent(analysis=analysis, race_name="Test Run", report_date="2026-03-18")

    report_path = settings.base_dir / "data" / "test_report.md"
    report_path.write_text(report, encoding="utf-8")

    _ok(f"Report saved to: {report_path}")
    typer.echo("\n" + "─" * 60)
    typer.echo(report[:1000] + ("\n[... truncated, see data/test_report.md for full report]" if len(report) > 1000 else ""))


@app.command(name="all")
def run_all() -> None:
    """Run all component tests in sequence (stops on first failure)."""
    typer.echo("\n=== Running all component tests ===")
    for fn in [qdrant, ollama, embed, sources, extract]:
        try:
            fn()
        except SystemExit:
            _fail("Test suite aborted.")
            raise typer.Exit(1)
    _ok("\nAll component tests passed! Run 'python test_main.py mini-pipeline' for end-to-end test.")


if __name__ == "__main__":
    app()

"""F1 Intelligence Agent — main entry point.

Usage:
  python main.py run            # full pipeline (scrape → extract → analyze → report → publish)
  python main.py scrape         # discovery + extraction only
  python main.py analyze        # analysis only (uses existing Qdrant data)
  python main.py report         # generate + save report (no publish)
  python main.py publish        # generate + publish to Notion
  python main.py schedule       # start the weekly cron scheduler (blocking)
  python main.py search QUERY   # semantic search in the knowledge base
"""

from __future__ import annotations

from datetime import date

import typer

from utils.logger import get_logger

app = typer.Typer(help="F1 Paddock Intelligence Agent", add_completion=False)
logger = get_logger("main")


@app.command()
def run(
    race: str = typer.Option("", "--race", "-r", help="Race name for the report title"),
    publish: bool = typer.Option(False, "--publish", "-p", help="Publish to Notion"),
) -> None:
    """Run the full pipeline: scrape → extract → analyze → report (→ publish)."""
    from agents.analysis_agent import run_analysis_agent
    from agents.extraction_agent import run_extraction_agent
    from agents.report_agent import run_report_agent
    from agents.research_agent import run_research_agent
    from config.settings import settings

    logger.info("=== Full pipeline started ===")

    # 1. Research
    stubs = run_research_agent()
    logger.info(f"Research: {len(stubs)} new articles discovered")

    # 2. Extraction
    if stubs:
        stored = run_extraction_agent(stubs)
        logger.info(f"Extraction: {stored} articles stored in Qdrant")
    else:
        logger.info("Extraction: nothing new to process")

    # 3. Analysis
    analysis = run_analysis_agent()

    # 4. Report
    report_date = date.today().isoformat()
    report_text = run_report_agent(analysis=analysis, race_name=race, report_date=report_date)

    report_path = settings.base_dir / "data" / f"report_{report_date}.md"
    report_path.write_text(report_text, encoding="utf-8")
    logger.info(f"Report saved: {report_path}")

    if publish:
        _do_publish(report_text, race, report_date)


@app.command()
def scrape() -> None:
    """Discover and extract new articles only (no analysis or report)."""
    from agents.extraction_agent import run_extraction_agent
    from agents.research_agent import run_research_agent

    stubs = run_research_agent()
    logger.info(f"Research: {len(stubs)} new articles discovered")
    if stubs:
        stored = run_extraction_agent(stubs)
        logger.info(f"Extraction: {stored} articles stored")


@app.command()
def analyze(
    days: int = typer.Option(7, "--days", "-d", help="Lookback window in days"),
) -> None:
    """Run analysis agent on existing Qdrant data and print result."""
    import json
    from agents.analysis_agent import run_analysis_agent

    analysis = run_analysis_agent(lookback_days=days)
    typer.echo(json.dumps(analysis, indent=2))


@app.command()
def report(
    race: str = typer.Option("", "--race", "-r", help="Race name"),
    days: int = typer.Option(7, "--days", "-d", help="Lookback window for analysis"),
) -> None:
    """Generate report from existing data and save locally."""
    from agents.analysis_agent import run_analysis_agent
    from agents.report_agent import run_report_agent
    from config.settings import settings

    analysis = run_analysis_agent(lookback_days=days)
    report_date = date.today().isoformat()
    report_text = run_report_agent(analysis=analysis, race_name=race, report_date=report_date)

    report_path = settings.base_dir / "data" / f"report_{report_date}.md"
    report_path.write_text(report_text, encoding="utf-8")
    logger.info(f"Report saved: {report_path}")
    typer.echo(report_text)


@app.command()
def publish(
    race: str = typer.Option("", "--race", "-r", help="Race name"),
    days: int = typer.Option(7, "--days", "-d", help="Lookback window for analysis"),
) -> None:
    """Generate report and publish to Notion."""
    from agents.analysis_agent import run_analysis_agent
    from agents.report_agent import run_report_agent

    analysis = run_analysis_agent(lookback_days=days)
    report_date = date.today().isoformat()
    report_text = run_report_agent(analysis=analysis, race_name=race, report_date=report_date)
    _do_publish(report_text, race, report_date)


@app.command()
def schedule() -> None:
    """Start the weekly cron scheduler (blocking — runs until interrupted)."""
    from scheduler.weekly_job import start_scheduler

    start_scheduler()


@app.command()
def search(
    query: str = typer.Argument(..., help="Semantic search query"),
    top_k: int = typer.Option(5, "--top-k", "-k", help="Number of results"),
) -> None:
    """Semantic search in the Qdrant knowledge base."""
    import json
    from database.vector_store import search as vector_search

    results = vector_search(query, top_k=top_k)
    for i, r in enumerate(results, 1):
        typer.echo(f"\n[{i}] score={r['score']:.3f} | {r.get('source')} | {r.get('title', '')[:80]}")
        typer.echo(f"    URL: {r.get('url')}")
        typer.echo(f"    Date: {r.get('publish_date', '')[:10]}")


def _do_publish(report_text: str, race: str, report_date: str) -> None:
    from delivery.notion_publisher import publish_report

    url = publish_report(report_text, race_name=race, report_date=report_date)
    if url:
        typer.echo(f"Published to Notion: {url}")
    else:
        typer.echo("Notion publish skipped. Check logs for details.")


if __name__ == "__main__":
    app()

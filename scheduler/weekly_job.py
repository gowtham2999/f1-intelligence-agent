"""Weekly job scheduler with India Timing Rule.

Schedule (all times IST = UTC+5:30):
  Friday    22:00  — collect articles (skip if Americas race)
  Saturday  22:00  — collect articles (+ Americas FP1/FP2 catch-up)
  Sunday    22:00  — collect post-race articles (skip if Americas late-finish)
  Monday    05:00  — Americas late-finish post-race collection
  Monday    08:00  — generate report + publish to Notion
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from agents.analysis_agent import run_analysis_agent
from agents.extraction_agent import run_extraction_agent
from agents.report_agent import run_report_agent
from agents.research_agent import run_research_agent
from config.settings import F1_2026_CALENDAR, RaceWeekend, settings
from delivery.notion_publisher import publish_report
from utils.logger import get_logger

logger = get_logger(__name__)

IST = ZoneInfo("Asia/Kolkata")
STATE_FILE = settings.base_dir / "data" / "scheduler_state.json"

AMERICAS_LATE_RACES = {"Miami", "Canada", "USA", "Mexico", "Brazil"}


# ── State helpers ─────────────────────────────────────────────────────────────

def _load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text())
        except Exception:
            pass
    return {}


def _save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2))


# ── Race weekend detection ────────────────────────────────────────────────────

def _current_race_weekend() -> RaceWeekend | None:
    """
    Return the RaceWeekend whose race falls within the current week
    (Mon–Sun window centered on today).
    """
    today = date.today()
    # Monday of this week
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)

    # We don't have exact race dates in the calendar — use ordinal approximation.
    # The 2026 season runs roughly from mid-March to late November.
    # We match by checking if any race weekend overlaps with the current Mon-Sun.
    # Since we don't have exact dates, use a simple heuristic:
    # count weeks from season start (2026-03-15 = first race weekend, Australia R1).
    season_start = date(2026, 3, 15)  # Australia race weekend
    weeks_since_start = (today - season_start).days // 7

    if weeks_since_start < 0 or weeks_since_start >= len(F1_2026_CALENDAR):
        return None

    return F1_2026_CALENDAR[weeks_since_start]


# ── Collection jobs ───────────────────────────────────────────────────────────

def _collect_articles() -> int:
    """Run research + extraction pipeline. Returns count of stored articles."""
    logger.info("Scheduler: starting article collection")
    stubs = run_research_agent()
    if not stubs:
        logger.info("Scheduler: no new articles found")
        return 0
    count = run_extraction_agent(stubs)
    logger.info(f"Scheduler: collection complete — {count} articles stored")
    return count


def job_friday_collection() -> None:
    logger.info("=== Friday Night Collection Job ===")
    state = _load_state()
    weekend = _current_race_weekend()

    if weekend and weekend.is_americas:
        logger.info(
            f"India Timing Rule: {weekend.name} is an Americas race. "
            "Skipping Friday collection — will catch up on Saturday."
        )
        state["americas_friday_skipped"] = True
        state["current_race"] = weekend.name
        _save_state(state)
        return

    _collect_articles()
    state["americas_friday_skipped"] = False
    state["current_race"] = weekend.name if weekend else ""
    _save_state(state)


def job_saturday_collection() -> None:
    logger.info("=== Saturday Night Collection Job ===")
    state = _load_state()

    if state.get("americas_friday_skipped"):
        logger.info(
            "India Timing Rule catch-up: pulling Friday FP1/FP2 content now (Americas race)."
        )

    _collect_articles()
    state["americas_friday_skipped"] = False
    _save_state(state)


def job_sunday_collection() -> None:
    logger.info("=== Sunday Night Collection Job ===")
    state = _load_state()
    weekend = _current_race_weekend()

    if weekend and weekend.is_late_americas:
        logger.info(
            f"India Timing Rule: {weekend.name} race ends after midnight IST. "
            "Skipping Sunday post-race collection — will run at Monday 05:00 IST."
        )
        state["americas_late_skip"] = True
        _save_state(state)
        return

    _collect_articles()
    state["americas_late_skip"] = False
    _save_state(state)


def job_monday_early_collection() -> None:
    """Run only for Americas late-finish races."""
    logger.info("=== Monday Early Collection Job (Americas late-finish) ===")
    state = _load_state()

    if not state.get("americas_late_skip"):
        logger.debug("Monday early collection: not an Americas late-finish weekend, skipping.")
        return

    _collect_articles()
    state["americas_late_skip"] = False
    _save_state(state)


def job_monday_report() -> None:
    logger.info("=== Monday Report Generation Job ===")
    state = _load_state()
    race_name = state.get("current_race", "")

    # Run analysis over the past 7 days
    analysis = run_analysis_agent(lookback_days=7)

    # Generate report
    report_date = date.today().isoformat()
    report_text = run_report_agent(
        analysis=analysis,
        race_name=race_name,
        report_date=report_date,
    )

    # Save report locally
    report_path = settings.base_dir / "data" / f"report_{report_date}.md"
    report_path.write_text(report_text, encoding="utf-8")
    logger.info(f"Report saved locally: {report_path}")

    # Publish to Notion
    url = publish_report(report_text, race_name=race_name, report_date=report_date)
    if url:
        logger.info(f"Report published to Notion: {url}")
    else:
        logger.info("Notion publish skipped (not configured or failed). Report saved locally.")


# ── Scheduler setup ───────────────────────────────────────────────────────────

def start_scheduler() -> None:
    """Start the APScheduler blocking scheduler with IST cron jobs."""
    scheduler = BlockingScheduler(timezone=IST)

    # Friday 22:00 IST
    scheduler.add_job(
        job_friday_collection,
        CronTrigger(day_of_week="fri", hour=22, minute=0, timezone=IST),
        id="friday_collection",
        name="Friday Night Article Collection",
    )

    # Saturday 22:00 IST
    scheduler.add_job(
        job_saturday_collection,
        CronTrigger(day_of_week="sat", hour=22, minute=0, timezone=IST),
        id="saturday_collection",
        name="Saturday Night Article Collection",
    )

    # Sunday 22:00 IST
    scheduler.add_job(
        job_sunday_collection,
        CronTrigger(day_of_week="sun", hour=22, minute=0, timezone=IST),
        id="sunday_collection",
        name="Sunday Night Article Collection",
    )

    # Monday 05:00 IST — Americas late-finish catch-up
    scheduler.add_job(
        job_monday_early_collection,
        CronTrigger(day_of_week="mon", hour=5, minute=0, timezone=IST),
        id="monday_early_collection",
        name="Monday Early Americas Post-Race Collection",
    )

    # Monday 08:00 IST — report generation + publish
    scheduler.add_job(
        job_monday_report,
        CronTrigger(day_of_week="mon", hour=8, minute=0, timezone=IST),
        id="monday_report",
        name="Monday Weekly Report Generation",
    )

    logger.info("Scheduler started. Jobs scheduled (all times IST):")
    logger.info("  Fri 22:00 — Article collection (skip if Americas)")
    logger.info("  Sat 22:00 — Article collection (+ Americas catch-up)")
    logger.info("  Sun 22:00 — Post-race collection (skip if Americas late-finish)")
    logger.info("  Mon 05:00 — Americas late-finish post-race collection")
    logger.info("  Mon 08:00 — Report generation + Notion publish")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")

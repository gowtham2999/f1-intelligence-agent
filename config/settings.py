"""Central configuration — loaded once at startup."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    # LLM
    ollama_base_url: str = field(
        default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    )
    ollama_model: str = field(
        default_factory=lambda: os.getenv("OLLAMA_MODEL", "qwen2.5:32b")
    )

    # Qdrant
    qdrant_host: str = field(
        default_factory=lambda: os.getenv("QDRANT_HOST", "localhost")
    )
    qdrant_port: int = field(
        default_factory=lambda: int(os.getenv("QDRANT_PORT", "6333"))
    )
    qdrant_collection: str = field(
        default_factory=lambda: os.getenv("QDRANT_COLLECTION", "f1_articles")
    )

    # Notion
    notion_api_key: Optional[str] = field(
        default_factory=lambda: os.getenv("NOTION_API_KEY")
    )
    notion_database_id: Optional[str] = field(
        default_factory=lambda: os.getenv("NOTION_DATABASE_ID")
    )

    # Embedding
    embedding_model: str = field(
        default_factory=lambda: os.getenv(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        )
    )
    embedding_dim: int = 384  # all-MiniLM-L6-v2 output dimension

    # Paths
    base_dir: Path = BASE_DIR
    articles_dir: Path = BASE_DIR / "data" / "articles"
    seen_urls_file: Path = BASE_DIR / "data" / "seen_urls.json"

    # Scraping
    request_timeout: int = 30
    request_delay: float = 1.5  # seconds between requests

    # Analysis window
    analysis_lookback_days: int = 7

    @property
    def notion_configured(self) -> bool:
        return bool(self.notion_api_key and self.notion_database_id)


settings = Settings()


# ---------------------------------------------------------------------------
# 2026 F1 Calendar (race weekends with IST times and Americas flag)
# ---------------------------------------------------------------------------

@dataclass
class RaceWeekend:
    round: int
    name: str
    country: str
    is_sprint: bool
    # IST race start time as (weekday 0=Mon, hour, minute)
    # weekday: 6=Sunday
    race_day: int   # 0=Mon … 6=Sun
    race_hour: int
    race_minute: int
    is_americas: bool = False        # → apply India Timing Rule
    is_late_americas: bool = False   # → Sunday race ends after midnight IST (Mon post-race collection)


F1_2026_CALENDAR: list[RaceWeekend] = [
    RaceWeekend(1,  "Australia",   "AU", False, 6, 9,  30),
    RaceWeekend(2,  "China",       "CN", True,  6, 12, 30),
    RaceWeekend(3,  "Japan",       "JP", False, 6, 10, 30),
    RaceWeekend(4,  "Bahrain",     "BH", False, 6, 20, 30),
    RaceWeekend(5,  "Saudi Arabia","SA", False, 6, 22, 30),
    RaceWeekend(6,  "Miami",       "US", True,  0, 1,  30,  is_americas=True, is_late_americas=True),
    RaceWeekend(7,  "Canada",      "CA", False, 6, 23, 30,  is_americas=True, is_late_americas=True),
    RaceWeekend(8,  "Monaco",      "MC", False, 6, 19, 30),
    RaceWeekend(9,  "Barcelona",   "ES", False, 6, 19, 30),
    RaceWeekend(10, "Austria",     "AT", False, 6, 19, 30),
    RaceWeekend(11, "Britain",     "GB", True,  6, 20, 30),
    RaceWeekend(12, "Belgium",     "BE", False, 6, 19, 30),
    RaceWeekend(13, "Hungary",     "HU", False, 6, 19, 30),
    RaceWeekend(14, "Netherlands", "NL", True,  6, 19, 30),
    RaceWeekend(15, "Italy",       "IT", False, 6, 19, 30),
    RaceWeekend(16, "Madrid",      "ES", False, 6, 19, 30),
    RaceWeekend(17, "Azerbaijan",  "AZ", False, 6, 16, 30),
    RaceWeekend(18, "Singapore",   "SG", True,  6, 17, 30),
    RaceWeekend(19, "USA",         "US", False, 6, 23, 30,  is_americas=True, is_late_americas=True),
    RaceWeekend(20, "Mexico",      "MX", False, 0, 0,  30,  is_americas=True, is_late_americas=True),
    RaceWeekend(21, "Brazil",      "BR", False, 6, 22, 30,  is_americas=True, is_late_americas=True),
    RaceWeekend(22, "Las Vegas",   "US", False, 6, 1,  30,  is_americas=True, is_late_americas=False),
    RaceWeekend(23, "Qatar",       "QA", False, 6, 19, 30),
    RaceWeekend(24, "Abu Dhabi",   "AE", False, 6, 19, 30),
]

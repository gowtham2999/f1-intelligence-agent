"""URL discovery: RSS parsing + lightweight HTML scraping with deduplication."""

from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}

# URLs containing any of these substrings are skipped before extraction is attempted
SKIP_URL_PATTERNS = [
    "iplayer",
    "/video/",
    "/watch?",
    "youtube.com",
    "youtu.be",
    "vimeo.com",
    "dailymotion.com",
    "/podcast",
    "/gallery",
    "/photo",
    "/live-blog",
]


def _is_skippable_url(url: str) -> bool:
    lower = url.lower()
    return any(pat in lower for pat in SKIP_URL_PATTERNS)


# ── Deduplication ─────────────────────────────────────────────────────────────

def _load_seen_urls() -> set[str]:
    path = settings.seen_urls_file
    if path.exists():
        try:
            return set(json.loads(path.read_text()))
        except Exception:
            return set()
    return set()


def _save_seen_urls(seen: set[str]) -> None:
    settings.seen_urls_file.parent.mkdir(parents=True, exist_ok=True)
    settings.seen_urls_file.write_text(json.dumps(list(seen), indent=2))


def _url_hash(url: str) -> str:
    return hashlib.sha256(url.strip().encode()).hexdigest()


# ── RSS Fetching ──────────────────────────────────────────────────────────────

def _parse_rss_feed(feed_url: str, source_name: str) -> list[dict]:
    """Parse an RSS/Atom feed and return a list of article stubs."""
    try:
        parsed = feedparser.parse(feed_url)
        articles = []
        for entry in parsed.entries:
            url = entry.get("link", "")
            if not url or _is_skippable_url(url):
                continue
            # Google News feeds wrap in a redirect — the actual URL is in the link
            title = entry.get("title", "No title")
            published = _parse_date(entry)
            articles.append(
                {
                    "title": title,
                    "url": url,
                    "source": source_name,
                    "published_date": published,
                }
            )
        logger.debug(f"RSS [{source_name}] → {len(articles)} entries")
        return articles
    except Exception as exc:
        logger.warning(f"RSS parse failed for {source_name}: {exc}")
        return []


def _parse_date(entry: dict) -> str:
    for key in ("published_parsed", "updated_parsed"):
        val = entry.get(key)
        if val:
            try:
                return datetime(*val[:6]).isoformat()
            except Exception:
                pass
    return datetime.utcnow().isoformat()


# ── HTML Scraping Fallback ────────────────────────────────────────────────────

def _scrape_html_links(url: str, source_name: str) -> list[dict]:
    """Scrape article links from a page when no RSS feed is available."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=settings.request_timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")
        base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

        articles = []
        seen_hrefs: set[str] = set()

        for a_tag in soup.find_all("a", href=True):
            href: str = a_tag["href"]
            if not href or href.startswith("#") or href.startswith("javascript"):
                continue
            full_url = urljoin(base, href)
            # Rough heuristic: links that look like articles
            if len(href) < 20 or _is_skippable_url(full_url):
                continue
            if full_url in seen_hrefs:
                continue
            seen_hrefs.add(full_url)

            title = a_tag.get_text(strip=True) or "No title"
            if len(title) < 10:
                continue

            articles.append(
                {
                    "title": title[:200],
                    "url": full_url,
                    "source": source_name,
                    "published_date": datetime.utcnow().isoformat(),
                }
            )

        logger.debug(f"HTML scrape [{source_name}] → {len(articles)} candidate links")
        return articles[:50]  # cap to avoid noise
    except Exception as exc:
        logger.warning(f"HTML scrape failed for {source_name}: {exc}")
        return []


# ── Public API ────────────────────────────────────────────────────────────────

def discover_new_articles(sources: list[dict]) -> list[dict]:
    """
    Given a list of source dicts from source_registry, discover new article stubs.
    Filters out already-seen URLs. Returns only new ones.
    """
    seen = _load_seen_urls()
    new_articles: list[dict] = []

    for source in sources:
        name = source["name"]
        feed_url: Optional[str] = source.get("feed_url")
        page_url: str = source["url"]

        if feed_url:
            candidates = _parse_rss_feed(feed_url, name)
        else:
            candidates = _scrape_html_links(page_url, name)

        for article in candidates:
            url = article["url"]
            h = _url_hash(url)
            if h not in seen:
                new_articles.append(article)
                seen.add(h)

        time.sleep(settings.request_delay)

    _save_seen_urls(seen)
    logger.info(f"Discovered {len(new_articles)} new articles across {len(sources)} sources")
    return new_articles

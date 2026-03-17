"""Full article extraction: newspaper3k primary, BeautifulSoup fallback."""

from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from newspaper import Article as NewspaperArticle

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )
}


def _safe_filename(url: str) -> str:
    """Convert URL to a safe filename (no slashes/colons)."""
    slug = re.sub(r"[^\w\-]", "_", urlparse(url).path.strip("/"))
    return (slug or "article")[:80] + ".json"


def _extract_with_newspaper(url: str) -> dict | None:
    try:
        art = NewspaperArticle(url)
        art.download()
        art.parse()
        if not art.text or len(art.text) < 200:
            return None
        return {
            "title": art.title or "",
            "author": ", ".join(art.authors) if art.authors else "",
            "publish_date": art.publish_date.isoformat() if art.publish_date else "",
            "article_text": art.text,
            "method": "newspaper3k",
        }
    except Exception as exc:
        logger.debug(f"newspaper3k failed for {url}: {exc}")
        return None


def _extract_with_bs4(url: str) -> dict | None:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=settings.request_timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        # Try common article containers
        body = None
        for selector in ["article", "main", '[class*="article"]', '[class*="content"]']:
            body = soup.select_one(selector)
            if body:
                break
        if not body:
            body = soup.body

        paragraphs = body.find_all("p") if body else []
        text = "\n".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 40)

        if len(text) < 200:
            return None

        title_tag = soup.find("h1") or soup.find("title")
        title = title_tag.get_text(strip=True) if title_tag else ""

        return {
            "title": title,
            "author": "",
            "publish_date": "",
            "article_text": text,
            "method": "bs4",
        }
    except Exception as exc:
        logger.debug(f"BS4 failed for {url}: {exc}")
        return None


def extract_article(article_stub: dict) -> dict | None:
    """
    Given a stub {title, url, source, published_date}, fetch and extract full text.
    Returns enriched dict or None on failure. Saves raw article to data/articles/.
    """
    url: str = article_stub["url"]
    source: str = article_stub.get("source", "unknown")

    logger.debug(f"Extracting: {url}")

    # Try newspaper3k first
    data = _extract_with_newspaper(url)
    if not data:
        data = _extract_with_bs4(url)

    if not data:
        logger.warning(f"Could not extract article: {url}")
        return None

    article = {
        "title": data["title"] or article_stub.get("title", ""),
        "url": url,
        "source": source,
        "author": data["author"],
        "publish_date": data["publish_date"] or article_stub.get("published_date", ""),
        "article_text": data["article_text"],
        "extraction_method": data["method"],
        "extracted_at": datetime.utcnow().isoformat(),
    }

    # Persist to disk
    _save_article(article)
    time.sleep(settings.request_delay)
    return article


def _save_article(article: dict) -> None:
    """Save article JSON to data/articles/."""
    settings.articles_dir.mkdir(parents=True, exist_ok=True)
    filename = _safe_filename(article["url"])
    path = settings.articles_dir / filename
    path.write_text(json.dumps(article, ensure_ascii=False, indent=2))
    logger.debug(f"Saved article → {path.name}")


def extract_articles_batch(stubs: list[dict]) -> list[dict]:
    """Extract a batch of articles, skipping failures."""
    results = []
    for stub in stubs:
        article = extract_article(stub)
        if article:
            results.append(article)
    logger.info(f"Extracted {len(results)}/{len(stubs)} articles successfully")
    return results

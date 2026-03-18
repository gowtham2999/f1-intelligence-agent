"""Qdrant vector store — CRUD operations and semantic search."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any, Optional
import time as _time

from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
    PointStruct,
    Range,
    VectorParams,
)

from config.settings import settings
from database.embedding_engine import embed_text, embed_texts
from utils.logger import get_logger

logger = get_logger(__name__)


def _get_client() -> QdrantClient:
    return QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port)


def ensure_collection() -> None:
    """Create the Qdrant collection if it doesn't already exist."""
    client = _get_client()
    existing = [c.name for c in client.get_collections().collections]
    if settings.qdrant_collection not in existing:
        client.create_collection(
            collection_name=settings.qdrant_collection,
            vectors_config=VectorParams(
                size=settings.embedding_dim,
                distance=Distance.COSINE,
            ),
        )
        logger.info(f"Created Qdrant collection: {settings.qdrant_collection}")
    else:
        logger.debug(f"Qdrant collection already exists: {settings.qdrant_collection}")


def store_article(article: dict, extracted_insights: dict | None = None) -> str:
    """
    Embed and store a full article record in Qdrant.
    Returns the point ID.
    """
    client = _get_client()
    point_id = str(uuid.uuid4())

    text_to_embed = f"{article.get('title', '')} {article.get('article_text', '')[:2000]}"
    vector = embed_text(text_to_embed)

    payload: dict[str, Any] = {
        "url": article.get("url", ""),
        "title": article.get("title", ""),
        "source": article.get("source", ""),
        "author": article.get("author", ""),
        "publish_date": article.get("publish_date", ""),
        "extracted_at": article.get("extracted_at", datetime.utcnow().isoformat()),
        "extracted_at_ts": _time.time(),  # Unix timestamp for Range filtering
        # Store truncated text to keep payload size manageable
        "article_text": article.get("article_text", "")[:4000],
        # Structured insights from LLM extraction (may be None)
        "team_names": [],
        "technical_upgrades": [],
        "driver_quotes": [],
        "performance_insights": [],
        "strategy_signals": [],
        "regulatory_changes": [],
        "team_tags": article.get("tags", []),
        "upgrade_tags": [],
    }

    if extracted_insights:
        for key in (
            "team_names", "technical_upgrades", "driver_quotes",
            "performance_insights", "strategy_signals", "regulatory_changes",
        ):
            val = extracted_insights.get(key)
            if isinstance(val, list):
                payload[key] = val
            elif isinstance(val, str):
                payload[key] = [val]

        upgrade_tags = extracted_insights.get("technical_upgrades", [])
        payload["upgrade_tags"] = upgrade_tags if isinstance(upgrade_tags, list) else []
        payload["team_tags"] = extracted_insights.get("team_names", [])

    client.upsert(
        collection_name=settings.qdrant_collection,
        points=[PointStruct(id=point_id, vector=vector, payload=payload)],
    )
    logger.debug(f"Stored article in Qdrant: {article.get('title', point_id)[:60]}")
    return point_id


def article_already_stored(url: str) -> bool:
    """Check if a URL is already in the vector store."""
    client = _get_client()
    results = client.scroll(
        collection_name=settings.qdrant_collection,
        scroll_filter=Filter(
            must=[FieldCondition(key="url", match=MatchValue(value=url))]
        ),
        limit=1,
        with_payload=False,
        with_vectors=False,
    )
    return len(results[0]) > 0


def search(query: str, top_k: int = 10, team_filter: str | None = None) -> list[dict]:
    """
    Semantic search. Optionally filter by team name.
    Example: search("Ferrari upgrades in the last 3 races")
    """
    client = _get_client()
    query_vector = embed_text(query)

    conditions = []
    if team_filter:
        conditions.append(
            FieldCondition(key="team_names", match=MatchAny(any=[team_filter]))
        )

    search_filter = Filter(must=conditions) if conditions else None

    results = client.search(
        collection_name=settings.qdrant_collection,
        query_vector=query_vector,
        query_filter=search_filter,
        limit=top_k,
        with_payload=True,
    )
    return [{"score": r.score, **r.payload} for r in results]


def get_articles_since(days: int = 7) -> list[dict]:
    """Retrieve all articles published or extracted within the last N days."""
    client = _get_client()
    cutoff_ts = _time.time() - (days * 86400)  # Unix timestamp

    all_articles: list[dict] = []
    offset = None

    while True:
        results, next_offset = client.scroll(
            collection_name=settings.qdrant_collection,
            scroll_filter=Filter(
                must=[
                    FieldCondition(
                        key="extracted_at_ts",
                        range=Range(gte=cutoff_ts),
                    )
                ]
            ),
            limit=100,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        all_articles.extend(r.payload for r in results)
        if next_offset is None:
            break
        offset = next_offset

    logger.info(f"Retrieved {len(all_articles)} articles from last {days} days")
    return all_articles

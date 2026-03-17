"""Extraction Agent — fetches full articles and uses the LLM to extract structured insights.

LangGraph StateGraph:
  fetch_articles → llm_extract → store_to_qdrant → output
"""

from __future__ import annotations

import json
import re
from typing import TypedDict

from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from config.settings import settings
from database.vector_store import ensure_collection, store_article
from scraper.article_extractor import extract_articles_batch
from utils.logger import get_logger

logger = get_logger(__name__)

EXTRACTION_SYSTEM_PROMPT = """You are a Formula 1 paddock intelligence analyst.

From the article provided, extract the following and return ONLY valid JSON — no markdown, no explanation:

{
  "team_names": ["list of F1 teams mentioned"],
  "technical_upgrades": ["list of technical upgrade descriptions"],
  "driver_quotes": ["list of notable direct quotes from drivers"],
  "performance_insights": ["list of performance-related insights"],
  "strategy_signals": ["list of strategic observations or signals"],
  "regulatory_changes": ["list of FIA/regulatory items mentioned"]
}

If a field has no relevant content, return an empty list for that field."""


class ExtractionState(TypedDict):
    article_stubs: list[dict]
    extracted_articles: list[dict]
    stored_count: int


# ── Nodes ─────────────────────────────────────────────────────────────────────

def fetch_articles(state: ExtractionState) -> ExtractionState:
    logger.info(f"Extraction agent: fetching {len(state['article_stubs'])} articles")
    articles = extract_articles_batch(state["article_stubs"])
    return {**state, "extracted_articles": articles}


def llm_extract(state: ExtractionState) -> ExtractionState:
    llm = ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.1,
        format="json",
    )

    enriched = []
    for article in state["extracted_articles"]:
        text = article.get("article_text", "")
        if not text:
            enriched.append({**article, "insights": {}})
            continue

        # Truncate to avoid context window issues
        truncated = text[:6000]
        prompt = f"Article title: {article.get('title', '')}\n\nArticle text:\n{truncated}"

        try:
            response = llm.invoke(
                [
                    SystemMessage(content=EXTRACTION_SYSTEM_PROMPT),
                    HumanMessage(content=prompt),
                ]
            )
            insights = _parse_json(response.content)
        except Exception as exc:
            logger.warning(f"LLM extraction failed for {article.get('url')}: {exc}")
            insights = {}

        enriched.append({**article, "insights": insights})
        logger.debug(f"Extracted insights for: {article.get('title', '')[:60]}")

    return {**state, "extracted_articles": enriched}


def store_to_qdrant(state: ExtractionState) -> ExtractionState:
    ensure_collection()
    count = 0
    for article in state["extracted_articles"]:
        insights = article.pop("insights", {})
        try:
            store_article(article, extracted_insights=insights)
            count += 1
        except Exception as exc:
            logger.warning(f"Failed to store article {article.get('url')}: {exc}")

    logger.info(f"Extraction agent: stored {count} articles in Qdrant")
    return {**state, "stored_count": count}


def _parse_json(text: str) -> dict:
    """Parse JSON, handling minor LLM formatting artifacts."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try extracting JSON block
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except Exception:
                pass
    return {}


# ── Graph ─────────────────────────────────────────────────────────────────────

def build_extraction_graph() -> StateGraph:
    graph = StateGraph(ExtractionState)
    graph.add_node("fetch_articles", fetch_articles)
    graph.add_node("llm_extract", llm_extract)
    graph.add_node("store_to_qdrant", store_to_qdrant)

    graph.set_entry_point("fetch_articles")
    graph.add_edge("fetch_articles", "llm_extract")
    graph.add_edge("llm_extract", "store_to_qdrant")
    graph.add_edge("store_to_qdrant", END)

    return graph.compile()


def run_extraction_agent(article_stubs: list[dict]) -> int:
    """
    Run the extraction agent on a list of article stubs.
    Returns the number of articles successfully stored.
    """
    if not article_stubs:
        logger.info("Extraction agent: no articles to process")
        return 0

    graph = build_extraction_graph()
    initial_state: ExtractionState = {
        "article_stubs": article_stubs,
        "extracted_articles": [],
        "stored_count": 0,
    }
    result = graph.invoke(initial_state)
    return result["stored_count"]

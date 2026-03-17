"""Research Agent — discovers new article URLs across all sources.

LangGraph StateGraph:
  load_sources → discover_urls → filter_seen → output
"""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, StateGraph

from database.vector_store import article_already_stored, ensure_collection
from scraper.news_scraper import discover_new_articles
from scraper.source_registry import SOURCE_REGISTRY
from utils.logger import get_logger

logger = get_logger(__name__)


class ResearchState(TypedDict):
    sources: list[dict]
    raw_candidates: list[dict]
    new_articles: list[dict]


# ── Nodes ─────────────────────────────────────────────────────────────────────

def load_sources(state: ResearchState) -> ResearchState:
    logger.info(f"Research agent: loading {len(SOURCE_REGISTRY)} sources")
    return {**state, "sources": SOURCE_REGISTRY}


def discover_urls(state: ResearchState) -> ResearchState:
    candidates = discover_new_articles(state["sources"])
    logger.info(f"Research agent: {len(candidates)} candidate URLs discovered")
    return {**state, "raw_candidates": candidates}


def filter_seen(state: ResearchState) -> ResearchState:
    """Filter out articles already in the vector store."""
    ensure_collection()
    new = []
    for stub in state["raw_candidates"]:
        if not article_already_stored(stub["url"]):
            new.append(stub)
    logger.info(f"Research agent: {len(new)} new URLs after deduplication")
    return {**state, "new_articles": new}


# ── Graph ─────────────────────────────────────────────────────────────────────

def build_research_graph() -> StateGraph:
    graph = StateGraph(ResearchState)
    graph.add_node("load_sources", load_sources)
    graph.add_node("discover_urls", discover_urls)
    graph.add_node("filter_seen", filter_seen)

    graph.set_entry_point("load_sources")
    graph.add_edge("load_sources", "discover_urls")
    graph.add_edge("discover_urls", "filter_seen")
    graph.add_edge("filter_seen", END)

    return graph.compile()


def run_research_agent() -> list[dict]:
    """Run the research agent and return new article stubs."""
    graph = build_research_graph()
    initial_state: ResearchState = {
        "sources": [],
        "raw_candidates": [],
        "new_articles": [],
    }
    result = graph.invoke(initial_state)
    return result["new_articles"]

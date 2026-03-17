"""Analysis Agent — retrieves past-week articles from Qdrant and runs collective LLM analysis.

LangGraph StateGraph:
  retrieve_articles → build_context → llm_analyze → output
"""

from __future__ import annotations

import json
import re
from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph

from config.settings import settings
from database.vector_store import get_articles_since
from utils.logger import get_logger

logger = get_logger(__name__)

ANALYSIS_SYSTEM_PROMPT = """You are an F1 paddock intelligence analyst preparing a briefing for team principals.

Analyze the collected articles from this race week and identify the following. Return ONLY valid JSON:

{
  "technical_development_trends": ["key technical themes and upgrade patterns across teams"],
  "team_performance_changes": ["notable performance shifts or revelations by team"],
  "driver_narratives": ["important driver storylines, tensions, or standout performances"],
  "strategic_insights": ["strategic patterns or approaches likely to influence the race"],
  "fia_regulatory_decisions": ["any FIA decisions, clarifications, or rule changes"],
  "championship_implications": ["how this weekend shapes the championship picture"],
  "race_context_summary": "a 2-3 sentence summary of the race weekend context"
}"""


class AnalysisState(TypedDict):
    lookback_days: int
    raw_articles: list[dict]
    context_text: str
    analysis: dict


# ── Nodes ─────────────────────────────────────────────────────────────────────

def retrieve_articles(state: AnalysisState) -> AnalysisState:
    days = state.get("lookback_days", settings.analysis_lookback_days)
    articles = get_articles_since(days=days)
    logger.info(f"Analysis agent: retrieved {len(articles)} articles for analysis")
    return {**state, "raw_articles": articles}


def build_context(state: AnalysisState) -> AnalysisState:
    """
    Build a condensed text context from the retrieved articles.
    We concatenate titles + insights to stay within the LLM context window.
    """
    articles = state["raw_articles"]
    if not articles:
        return {**state, "context_text": "No articles available for this period."}

    lines = []
    for art in articles:
        title = art.get("title", "Untitled")
        source = art.get("source", "")
        date = art.get("publish_date", "")[:10]
        teams = ", ".join(art.get("team_names", []))
        upgrades = " | ".join(art.get("technical_upgrades", [])[:3])
        quotes = " | ".join(art.get("driver_quotes", [])[:2])
        performance = " | ".join(art.get("performance_insights", [])[:2])
        strategy = " | ".join(art.get("strategy_signals", [])[:2])

        entry = f"[{date}] [{source}] {title}"
        if teams:
            entry += f"\n  Teams: {teams}"
        if upgrades:
            entry += f"\n  Upgrades: {upgrades}"
        if quotes:
            entry += f"\n  Quotes: {quotes}"
        if performance:
            entry += f"\n  Performance: {performance}"
        if strategy:
            entry += f"\n  Strategy: {strategy}"

        lines.append(entry)

    context = "\n\n".join(lines)
    # Cap at ~12000 chars to stay within context limits
    if len(context) > 12000:
        context = context[:12000] + "\n\n[... additional articles truncated ...]"

    logger.debug(f"Analysis context: {len(context)} chars from {len(articles)} articles")
    return {**state, "context_text": context}


def llm_analyze(state: AnalysisState) -> AnalysisState:
    context = state["context_text"]
    if not context or context == "No articles available for this period.":
        logger.warning("Analysis agent: no context to analyze")
        return {**state, "analysis": {}}

    llm = ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.2,
        format="json",
    )

    prompt = f"Here are the collected F1 intelligence articles from this race week:\n\n{context}"

    try:
        response = llm.invoke(
            [
                SystemMessage(content=ANALYSIS_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
        )
        analysis = _parse_json(response.content)
        logger.info("Analysis agent: LLM analysis complete")
    except Exception as exc:
        logger.error(f"Analysis LLM call failed: {exc}")
        analysis = {}

    return {**state, "analysis": analysis}


def _parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group())
            except Exception:
                pass
    return {}


# ── Graph ─────────────────────────────────────────────────────────────────────

def build_analysis_graph() -> StateGraph:
    graph = StateGraph(AnalysisState)
    graph.add_node("retrieve_articles", retrieve_articles)
    graph.add_node("build_context", build_context)
    graph.add_node("llm_analyze", llm_analyze)

    graph.set_entry_point("retrieve_articles")
    graph.add_edge("retrieve_articles", "build_context")
    graph.add_edge("build_context", "llm_analyze")
    graph.add_edge("llm_analyze", END)

    return graph.compile()


def run_analysis_agent(lookback_days: int | None = None) -> dict:
    """Run the analysis agent. Returns the structured analysis dict."""
    graph = build_analysis_graph()
    initial_state: AnalysisState = {
        "lookback_days": lookback_days or settings.analysis_lookback_days,
        "raw_articles": [],
        "context_text": "",
        "analysis": {},
    }
    result = graph.invoke(initial_state)
    return result["analysis"]

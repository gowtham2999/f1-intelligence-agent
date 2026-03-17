"""Report Agent — converts structured analysis into the final paddock intelligence report.

LangGraph StateGraph:
  format_sections → assemble_report → output
"""

from __future__ import annotations

from datetime import date, datetime
from typing import TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama
from langgraph.graph import END, StateGraph

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)

REPORT_SYSTEM_PROMPT = """You are an F1 paddock intelligence analyst writing the weekly paddock report.

Using the structured analysis provided, write the following sections in clean, analytical prose.
Be concise but specific. Avoid generic statements. Write as if briefing a team principal.

Sections to write:
1. Race Context (2-3 sentences about this race weekend)
2. Technical War (bullet list of major upgrades by team)
3. Team Performance Outlook (brief comparative analysis)
4. Driver Narratives (key storylines)
5. Strategy Outlook (expected strategic approaches)
6. Key Unknowns (factors that could change the race outcome)
7. Prediction (expected competitive hierarchy, 1-2 sentences)

Write in plain text. Use "##" for section headers. Use "- " for bullet points."""


class ReportState(TypedDict):
    analysis: dict
    race_name: str
    report_date: str
    report_text: str


# ── Nodes ─────────────────────────────────────────────────────────────────────

def format_sections(state: ReportState) -> ReportState:
    """Pass — analysis is already structured; formatting happens in assemble_report."""
    return state


def assemble_report(state: ReportState) -> ReportState:
    analysis = state["analysis"]
    race_name = state.get("race_name", "")
    report_date = state.get("report_date", date.today().isoformat())

    if not analysis:
        logger.warning("Report agent: empty analysis — generating placeholder report")
        report = _placeholder_report(race_name, report_date)
        return {**state, "report_text": report}

    llm = ChatOllama(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        temperature=0.3,
    )

    analysis_summary = _format_analysis_for_prompt(analysis)
    prompt = (
        f"Race Weekend: {race_name}\n"
        f"Report Date: {report_date}\n\n"
        f"Structured Analysis:\n{analysis_summary}"
    )

    try:
        response = llm.invoke(
            [
                SystemMessage(content=REPORT_SYSTEM_PROMPT),
                HumanMessage(content=prompt),
            ]
        )
        body = response.content.strip()
    except Exception as exc:
        logger.error(f"Report LLM call failed: {exc}")
        body = _placeholder_report(race_name, report_date)

    header = (
        f"# F1 WEEKLY PADDOCK INTELLIGENCE REPORT\n"
        f"**{race_name} Grand Prix — Week of {report_date}**\n"
        f"*Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}*\n\n"
    )
    full_report = header + body

    logger.info(f"Report agent: report assembled ({len(full_report)} chars)")
    return {**state, "report_text": full_report}


def _format_analysis_for_prompt(analysis: dict) -> str:
    lines = []
    field_labels = {
        "race_context_summary": "Race Context",
        "technical_development_trends": "Technical Trends",
        "team_performance_changes": "Performance Changes",
        "driver_narratives": "Driver Narratives",
        "strategic_insights": "Strategic Insights",
        "fia_regulatory_decisions": "FIA/Regulatory",
        "championship_implications": "Championship Implications",
    }
    for key, label in field_labels.items():
        val = analysis.get(key)
        if not val:
            continue
        if isinstance(val, str):
            lines.append(f"{label}: {val}")
        elif isinstance(val, list):
            lines.append(f"{label}:")
            for item in val:
                lines.append(f"  - {item}")
    return "\n".join(lines)


def _placeholder_report(race_name: str, report_date: str) -> str:
    return (
        f"# F1 WEEKLY PADDOCK INTELLIGENCE REPORT\n"
        f"**{race_name} Grand Prix — Week of {report_date}**\n\n"
        "## Race Context\nInsufficient data collected for this reporting period.\n\n"
        "## Technical War\n- No upgrade data available.\n\n"
        "## Team Performance Outlook\nNo performance data available.\n\n"
        "## Driver Narratives\nNo notable driver storylines identified.\n\n"
        "## Strategy Outlook\nInsufficient data.\n\n"
        "## Key Unknowns\n- Data collection may have been incomplete.\n\n"
        "## Prediction\nUnable to generate prediction without sufficient data."
    )


# ── Graph ─────────────────────────────────────────────────────────────────────

def build_report_graph() -> StateGraph:
    graph = StateGraph(ReportState)
    graph.add_node("format_sections", format_sections)
    graph.add_node("assemble_report", assemble_report)

    graph.set_entry_point("format_sections")
    graph.add_edge("format_sections", "assemble_report")
    graph.add_edge("assemble_report", END)

    return graph.compile()


def run_report_agent(analysis: dict, race_name: str = "", report_date: str = "") -> str:
    """Generate the final report string from structured analysis."""
    graph = build_report_graph()
    initial_state: ReportState = {
        "analysis": analysis,
        "race_name": race_name or "Unknown",
        "report_date": report_date or date.today().isoformat(),
        "report_text": "",
    }
    result = graph.invoke(initial_state)
    return result["report_text"]

"""Notion publisher — creates a new page in a Notion database for each report."""

from __future__ import annotations

import re
from datetime import date

from notion_client import Client
from notion_client.errors import APIResponseError

from config.settings import settings
from utils.logger import get_logger

logger = get_logger(__name__)


def _get_client() -> Client:
    if not settings.notion_api_key:
        raise RuntimeError(
            "NOTION_API_KEY is not set. See README.md for Notion setup instructions."
        )
    return Client(auth=settings.notion_api_key)


def _markdown_to_blocks(markdown: str) -> list[dict]:
    """
    Convert a simple markdown string into Notion block objects.
    Supports: # heading1, ## heading2, ### heading3, - bullet, plain paragraphs.
    """
    blocks = []
    for line in markdown.splitlines():
        stripped = line.rstrip()

        if stripped.startswith("### "):
            blocks.append(_heading_block(3, stripped[4:]))
        elif stripped.startswith("## "):
            blocks.append(_heading_block(2, stripped[3:]))
        elif stripped.startswith("# "):
            blocks.append(_heading_block(1, stripped[2:]))
        elif stripped.startswith("- "):
            blocks.append(_bullet_block(stripped[2:]))
        elif stripped.startswith("**") and stripped.endswith("**"):
            # Bold line → treat as callout / subheading
            blocks.append(_paragraph_block(stripped, bold=True))
        elif stripped.startswith("*") and stripped.endswith("*"):
            # Italic line → paragraph
            blocks.append(_paragraph_block(stripped.strip("*"), italic=True))
        elif stripped:
            blocks.append(_paragraph_block(stripped))
        else:
            # Empty line — skip (Notion doesn't need explicit blank blocks)
            pass

    return blocks


def _rich_text(text: str, bold: bool = False, italic: bool = False) -> list[dict]:
    # Strip markdown bold/italic markers from text
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"\*(.+?)\*", r"\1", text)
    return [
        {
            "type": "text",
            "text": {"content": text[:2000]},
            "annotations": {"bold": bold, "italic": italic},
        }
    ]


def _heading_block(level: int, text: str) -> dict:
    key = f"heading_{level}"
    return {
        "object": "block",
        "type": key,
        key: {"rich_text": _rich_text(text)},
    }


def _paragraph_block(text: str, bold: bool = False, italic: bool = False) -> dict:
    return {
        "object": "block",
        "type": "paragraph",
        "paragraph": {"rich_text": _rich_text(text, bold=bold, italic=italic)},
    }


def _bullet_block(text: str) -> dict:
    return {
        "object": "block",
        "type": "bulleted_list_item",
        "bulleted_list_item": {"rich_text": _rich_text(text)},
    }


def publish_report(report_text: str, race_name: str = "", report_date: str = "") -> str | None:
    """
    Publish a report to Notion as a new page in the configured database.
    Returns the URL of the created page, or None on failure.
    """
    if not settings.notion_configured:
        logger.warning(
            "Notion is not configured. Skipping publish. "
            "Set NOTION_API_KEY and NOTION_DATABASE_ID in .env to enable."
        )
        return None

    today = report_date or date.today().isoformat()
    title = f"F1 Intelligence Report — {race_name + ' ' if race_name else ''}Week {today}"

    try:
        client = _get_client()

        # Notion API limits blocks per request to 100 — batch if needed
        all_blocks = _markdown_to_blocks(report_text)
        # Create page with first batch
        first_batch = all_blocks[:100]

        page = client.pages.create(
            parent={"database_id": settings.notion_database_id},
            properties={
                "title": {
                    "title": [{"type": "text", "text": {"content": title}}]
                }
            },
            children=first_batch,
        )

        page_id = page["id"]
        page_url = page.get("url", "")

        # Append remaining blocks in batches of 100
        for i in range(100, len(all_blocks), 100):
            batch = all_blocks[i : i + 100]
            client.blocks.children.append(block_id=page_id, children=batch)

        logger.info(f"Published report to Notion: {page_url}")
        return page_url

    except APIResponseError as exc:
        logger.error(f"Notion API error: {exc.code} — {exc.message}")
        return None
    except Exception as exc:
        logger.error(f"Failed to publish to Notion: {exc}")
        return None

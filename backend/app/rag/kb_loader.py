"""Loads curated music-theory, mood, genre, and scene JSON knowledge-base files."""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def load_knowledge_base(kb_dir: str | Path) -> List[Dict[str, Any]]:
    """Read every JSON file in kb_dir and return normalized knowledge-base entries."""
    directory = Path(kb_dir)
    if not directory.exists():
        logger.warning("Knowledge base directory not found: %s", directory)
        return []

    records: List[Dict[str, Any]] = []
    for json_path in sorted(directory.glob("*.json")):
        try:
            with json_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, list):
                logger.warning("Skipping %s: expected a JSON array.", json_path.name)
                continue
            for item in data:
                if not all(k in item for k in ("id", "category", "title", "content")):
                    continue
                tags = item.get("tags", [])
                embed_text = (
                    f"{item['title']}. Category: {item['category']}. "
                    f"Tags: {', '.join(tags)}. {item['content']}"
                )
                records.append(
                    {
                        "id": str(item["id"]),
                        "category": str(item["category"]),
                        "title": str(item["title"]),
                        "tags": [str(t) for t in tags],
                        "content": str(item["content"]),
                        "embed_text": embed_text,
                    }
                )
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Failed loading knowledge base file %s: %s", json_path, exc)

    logger.info("Loaded %d knowledge-base records from %s", len(records), directory)
    return records

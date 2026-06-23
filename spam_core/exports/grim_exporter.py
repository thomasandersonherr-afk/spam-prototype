from __future__ import annotations

import json
from pathlib import Path

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.models import IncludeExportConfig


def export_grim_jsonl(
    config: IncludeExportConfig,
    store: MockIntelbookAdapter,
    output_path: str | Path,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    relationships = store.list_relationships()

    lines: list[str] = []
    for obj in store.list_objects(config.object_types):
        related = [
            item.model_dump(mode="json")
            for item in relationships
            if item.source_object_id == obj.id or item.target_object_id == obj.id
        ]
        record = {
            "record_id": obj.id,
            "object_summary": f"{obj.name} is a synthetic {obj.type} object.",
            "properties": obj.properties,
            "relationships": related,
            "source_traceability": [item.model_dump(mode="json") for item in obj.source_assertions],
            "confidence": "mock",
        }
        lines.append(json.dumps(record, sort_keys=True))

    output.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return output

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.models import IncludeExportConfig


def export_json(
    config: IncludeExportConfig,
    store: MockIntelbookAdapter,
    output_path: str | Path,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    objects = store.list_objects(config.object_types)
    relationships = store.list_relationships()

    payload: dict[str, Any] = {
        "export_id": config.export_id,
        "objects": [],
    }
    for obj in objects:
        row: dict[str, Any] = {}
        if config.include.get("object_id", True):
            row["object_id"] = obj.id
        if config.include.get("object_name", True):
            row["object_name"] = obj.name
        if config.include.get("object_type", True):
            row["object_type"] = obj.type
        if config.include.get("properties", False):
            row["properties"] = obj.properties
        if config.include.get("source_assertions", False):
            row["source_assertions"] = [item.model_dump(mode="json") for item in obj.source_assertions]
        if config.include.get("relationships", False):
            row["relationships"] = [
                item.model_dump(mode="json")
                for item in relationships
                if item.source_object_id == obj.id or item.target_object_id == obj.id
            ]
        payload["objects"].append(row)

    output.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return output

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.models import CsvExportConfig, SpamObject


def export_csv(
    config: CsvExportConfig,
    store: MockIntelbookAdapter,
    output_path: str | Path,
) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    objects = store.list_objects(config.object_types)

    with output.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=[field.column_name for field in config.fields])
        writer.writeheader()
        for obj in objects:
            writer.writerow(
                {
                    field.column_name: _resolve_field(obj, field.source)
                    for field in config.fields
                }
            )
    return output


def _resolve_field(obj: SpamObject, source: str) -> Any:
    if source == "object.id":
        return obj.id
    if source == "object.name":
        return obj.name
    if source == "object.type":
        return obj.type
    if source.startswith("properties."):
        property_name = source.removeprefix("properties.")
        return obj.properties.get(property_name, "")
    raise ValueError(f"Unsupported CSV export source: {source}")

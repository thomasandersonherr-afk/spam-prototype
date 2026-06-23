from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.adapters.mock_meped import MockMepedAdapter
from spam_core.config_loader import PROJECT_ROOT, load_ontology, load_settings
from spam_core.models import AuditEvent, OntologyConfig, SourceAssertion, SpamObject


@dataclass(frozen=True)
class StructuredIngestResult:
    source_id: str
    object_id: str
    object_name: str
    object_type: str
    properties_ingested: int


def run_structured_ingest(
    articles_dir: str | Path | None = None,
    database_path: str | Path | None = None,
    ontology: OntologyConfig | None = None,
    store: MockIntelbookAdapter | None = None,
) -> list[StructuredIngestResult]:
    settings = load_settings()
    ontology = ontology or load_ontology()
    articles_path = _resolve_path(articles_dir or settings.paths.mock_meped_articles)
    db_path = _resolve_path(database_path or settings.app.database_path)

    source = MockMepedAdapter(articles_path)
    store = store or MockIntelbookAdapter(db_path)

    results: list[StructuredIngestResult] = []
    for article in source.list_articles():
        obj = article_to_object(article, ontology)
        store.upsert_object(obj)
        results.append(
            StructuredIngestResult(
                source_id=article["article_id"],
                object_id=obj.id,
                object_name=obj.name,
                object_type=obj.type,
                properties_ingested=len(obj.properties),
            )
        )
    if results:
        store.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="structured_ingest",
                summary=f"Structured ingest loaded {len(results)} mock MEPED article(s)",
                details={"results": [item.__dict__ for item in results]},
            )
        )
    return results


def article_to_object(article: dict[str, Any], ontology: OntologyConfig) -> SpamObject:
    article_id = _required_text(article, "article_id")
    system_name = _required_text(article, "system_name")
    object_type = _required_text(article, "object_type")
    raw_data = article.get("data", {})
    if not isinstance(raw_data, dict):
        raise ValueError(f"{article_id} data must be an object")

    properties: dict[str, Any] = {}
    unknown_ids: list[str] = []
    for dictionary_id, value in raw_data.items():
        property_name = ontology.property_name_for_dictionary_id(dictionary_id)
        if property_name is None:
            unknown_ids.append(dictionary_id)
            continue
        properties[property_name] = ontology.validate_property_value(property_name, value)

    if unknown_ids:
        raise ValueError(f"{article_id} has unknown data dictionary IDs: {sorted(unknown_ids)}")

    obj = SpamObject(
        id=make_object_id(object_type, system_name),
        name=system_name,
        type=object_type,
        properties=properties,
        source_assertions=[SourceAssertion(source_name="MEPED", source_id=article_id)],
    )
    return obj.validate_against(ontology)


def make_object_id(object_type: str, object_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", object_name.lower()).strip("-")
    return f"{object_type.lower()}:{slug}"


def _resolve_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate


def _required_text(data: dict[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Article {key} must be a non-empty string")
    return value

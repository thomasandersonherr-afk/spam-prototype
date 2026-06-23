from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any
from uuid import uuid4

from spam_core.models import (
    AuditEvent,
    CandidateOntologyProperty,
    CandidateStatus,
    CandidateType,
    CandidateUpdate,
    Relationship,
    SourceAssertion,
    SpamObject,
)


class MockIntelbookAdapter:
    def __init__(self, database_path: str | Path) -> None:
        self.database_path = database_path
        self._memory_connection: sqlite3.Connection | None = None
        if str(database_path) != ":memory:":
            Path(database_path).parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        if str(self.database_path) == ":memory:":
            if self._memory_connection is None:
                self._memory_connection = sqlite3.connect(":memory:")
                self._memory_connection.row_factory = sqlite3.Row
            return self._memory_connection

        connection = sqlite3.connect(self.database_path)
        connection.execute("PRAGMA journal_mode=MEMORY")
        connection.row_factory = sqlite3.Row
        return connection

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS objects (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    type TEXT NOT NULL,
                    properties_json TEXT NOT NULL,
                    source_assertions_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS relationships (
                    id TEXT PRIMARY KEY,
                    type TEXT NOT NULL,
                    source_object_id TEXT NOT NULL,
                    source_object_type TEXT NOT NULL,
                    target_object_id TEXT NOT NULL,
                    target_object_type TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    confidence REAL NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS candidates (
                    candidate_id TEXT PRIMARY KEY,
                    candidate_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS candidate_ontology_properties (
                    candidate_id TEXT PRIMARY KEY,
                    candidate_json TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    details_json TEXT NOT NULL
                )
                """
            )

    def upsert_object(self, obj: SpamObject) -> SpamObject:
        existing = self.get_object(obj.id)
        if existing:
            merged_properties = {**existing.properties, **obj.properties}
            seen_sources = {(item.source_name, item.source_id) for item in existing.source_assertions}
            source_assertions = list(existing.source_assertions)
            for assertion in obj.source_assertions:
                key = (assertion.source_name, assertion.source_id)
                if key not in seen_sources:
                    source_assertions.append(assertion)
            obj = obj.model_copy(
                update={
                    "properties": merged_properties,
                    "source_assertions": source_assertions,
                }
            )

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO objects (id, name, type, properties_json, source_assertions_json, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name=excluded.name,
                    type=excluded.type,
                    properties_json=excluded.properties_json,
                    source_assertions_json=excluded.source_assertions_json,
                    updated_at=excluded.updated_at
                """,
                (
                    obj.id,
                    obj.name,
                    obj.type,
                    json.dumps(obj.properties, sort_keys=True),
                    json.dumps([item.model_dump(mode="json") for item in obj.source_assertions], sort_keys=True),
                    obj.updated_at.isoformat(),
                ),
            )
        return obj

    def update_property(
        self,
        object_id: str,
        property_name: str,
        value: Any,
        source_name: str,
        source_id: str,
        evidence_span: str = "",
        confidence: float | None = None,
        reviewer: str = "local_user",
        note: str = "",
    ) -> SpamObject:
        obj = self.get_object(object_id)
        if obj is None:
            raise ValueError(f"Unknown object: {object_id}")

        source_assertion = SourceAssertion(
            source_name=source_name,
            source_id=source_id,
            evidence_span=evidence_span,
            confidence=confidence,
            approved_at=_utc_now(),
            reviewer=reviewer,
            note=note,
        )
        updated = obj.model_copy(
            update={
                "properties": {**obj.properties, property_name: value},
                "source_assertions": [*obj.source_assertions, source_assertion],
                "updated_at": _utc_now(),
            }
        )
        saved = self.upsert_object(updated)
        self.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="manual_property_update",
                summary=f"Updated {property_name} on {object_id}",
                details={
                    "object_id": object_id,
                    "property_name": property_name,
                    "value": value,
                    "source_id": source_id,
                    "note": note,
                },
            )
        )
        return saved

    def get_object(self, object_id: str) -> SpamObject | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM objects WHERE id = ?", (object_id,)).fetchone()
        return self._row_to_object(row) if row else None

    def list_objects(self, object_types: list[str] | None = None) -> list[SpamObject]:
        with self._connect() as connection:
            if object_types:
                placeholders = ", ".join("?" for _ in object_types)
                rows = connection.execute(
                    f"SELECT * FROM objects WHERE type IN ({placeholders}) ORDER BY type, name",
                    tuple(object_types),
                ).fetchall()
            else:
                rows = connection.execute("SELECT * FROM objects ORDER BY type, name").fetchall()
        return [self._row_to_object(row) for row in rows]

    def upsert_relationship(self, relationship: Relationship) -> Relationship:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO relationships (
                    id, type, source_object_id, source_object_type,
                    target_object_id, target_object_type, source_id, confidence
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    type=excluded.type,
                    source_object_id=excluded.source_object_id,
                    source_object_type=excluded.source_object_type,
                    target_object_id=excluded.target_object_id,
                    target_object_type=excluded.target_object_type,
                    source_id=excluded.source_id,
                    confidence=excluded.confidence
                """,
                (
                    relationship.id,
                    relationship.type,
                    relationship.source_object_id,
                    relationship.source_object_type,
                    relationship.target_object_id,
                    relationship.target_object_type,
                    relationship.source_id,
                    relationship.confidence,
                ),
            )
        return relationship

    def add_relationship(self, relationship: Relationship) -> Relationship:
        return self.upsert_relationship(relationship)

    def list_relationships(self) -> list[Relationship]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM relationships ORDER BY type, id").fetchall()
        return [Relationship.model_validate(dict(row)) for row in rows]

    def upsert_candidate(self, candidate: CandidateUpdate) -> CandidateUpdate:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO candidates (candidate_id, candidate_json)
                VALUES (?, ?)
                ON CONFLICT(candidate_id) DO UPDATE SET
                    candidate_json=excluded.candidate_json
                """,
                (
                    candidate.candidate_id,
                    json.dumps(candidate.model_dump(mode="json"), sort_keys=True),
                ),
            )
        return candidate

    def create_candidate(self, candidate: CandidateUpdate) -> CandidateUpdate:
        existing = self.get_candidate(candidate.candidate_id)
        if existing is not None:
            return existing
        return self.upsert_candidate(candidate)

    def get_candidate(self, candidate_id: str) -> CandidateUpdate | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT candidate_json FROM candidates WHERE candidate_id = ?",
                (candidate_id,),
            ).fetchone()
        return CandidateUpdate.model_validate_json(row["candidate_json"]) if row else None

    def list_candidates(self, status: CandidateStatus | None = None) -> list[CandidateUpdate]:
        with self._connect() as connection:
            rows = connection.execute("SELECT candidate_json FROM candidates ORDER BY candidate_id").fetchall()
        candidates = [CandidateUpdate.model_validate_json(row["candidate_json"]) for row in rows]
        if status is not None:
            candidates = [candidate for candidate in candidates if candidate.status == status]
        return candidates

    def update_candidate_status(
        self,
        candidate_id: str,
        status: CandidateStatus,
        reviewer_notes: str = "",
    ) -> CandidateUpdate:
        candidate = self.get_candidate(candidate_id)
        if candidate is None:
            raise ValueError(f"Unknown candidate: {candidate_id}")
        updated = candidate.model_copy(update={"status": status, "reviewer_notes": reviewer_notes})
        return self.upsert_candidate(updated)

    def approve_candidate(
        self,
        candidate_id: str,
        reviewer: str = "local_user",
        notes: str = "",
        proposed_properties: dict[str, Any] | None = None,
        confidence: float | None = None,
        relationship: Relationship | None = None,
    ) -> SpamObject | Relationship | None:
        candidate = self.get_candidate(candidate_id)
        if candidate is None:
            raise ValueError(f"Unknown candidate: {candidate_id}")

        reviewed = candidate.model_copy(
            update={
                "status": CandidateStatus.APPROVED,
                "reviewer_notes": notes,
                "proposed_properties": proposed_properties
                if proposed_properties is not None
                else candidate.proposed_properties,
                "confidence": confidence if confidence is not None else candidate.confidence,
                "proposed_relationship": relationship or candidate.proposed_relationship,
            }
        )
        self.upsert_candidate(reviewed)

        if reviewed.candidate_type == CandidateType.RELATIONSHIP:
            if reviewed.proposed_relationship is None:
                raise ValueError("Relationship candidate has no relationship payload")
            saved_relationship = self.add_relationship(reviewed.proposed_relationship)
            self.add_audit_event(
                AuditEvent(
                    event_id=f"audit:{uuid4()}",
                    event_type="candidate_approved",
                    summary=f"Approved relationship candidate {candidate_id}",
                    details=reviewed.model_dump(mode="json"),
                )
            )
            return saved_relationship

        if not reviewed.proposed_properties:
            raise ValueError("Property candidate has no proposed property payload")
        property_name, value = next(iter(reviewed.proposed_properties.items()))
        saved_object = self.update_property(
            object_id=reviewed.object_id or reviewed.candidate_id,
            property_name=property_name,
            value=value,
            source_name=reviewed.source_name,
            source_id=reviewed.source_id,
            evidence_span=reviewed.evidence_span,
            confidence=reviewed.confidence,
            reviewer=reviewer,
            note=notes,
        )
        self.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="candidate_approved",
                summary=f"Approved property candidate {candidate_id}",
                details=reviewed.model_dump(mode="json"),
            )
        )
        return saved_object

    def deny_candidate(
        self,
        candidate_id: str,
        reviewer: str = "local_user",
        notes: str = "",
    ) -> CandidateUpdate:
        updated = self.update_candidate_status(candidate_id, CandidateStatus.DENIED, notes)
        self.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="candidate_denied",
                summary=f"Denied candidate {candidate_id}",
                details={
                    "candidate_id": candidate_id,
                    "reviewer": reviewer,
                    "notes": notes,
                },
            )
        )
        return updated

    def add_audit_event(self, event: AuditEvent) -> AuditEvent:
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO audit_events (event_id, timestamp, event_type, actor, summary, details_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.timestamp.isoformat(),
                    event.event_type,
                    event.actor,
                    event.summary,
                    json.dumps(event.details, sort_keys=True),
                ),
            )
        return event

    def list_audit_events(self) -> list[AuditEvent]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM audit_events ORDER BY timestamp DESC, event_id DESC"
            ).fetchall()
        return [
            AuditEvent.model_validate(
                {
                    "event_id": row["event_id"],
                    "timestamp": row["timestamp"],
                    "event_type": row["event_type"],
                    "actor": row["actor"],
                    "summary": row["summary"],
                    "details": json.loads(row["details_json"]),
                }
            )
            for row in rows
        ]

    def create_candidate_ontology_property(
        self,
        candidate: CandidateOntologyProperty,
    ) -> CandidateOntologyProperty:
        existing = self.get_candidate_ontology_property(candidate.candidate_id)
        if existing is not None and existing.status == CandidateStatus.PENDING:
            return existing
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO candidate_ontology_properties (candidate_id, candidate_json)
                VALUES (?, ?)
                ON CONFLICT(candidate_id) DO UPDATE SET
                    candidate_json=excluded.candidate_json
                """,
                (
                    candidate.candidate_id,
                    json.dumps(candidate.model_dump(mode="json"), sort_keys=True),
                ),
            )
        self.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="ontology_candidate_created",
                summary=f"Proposed ontology property {candidate.property_name}",
                details=candidate.model_dump(mode="json"),
            )
        )
        return candidate

    def get_candidate_ontology_property(self, candidate_id: str) -> CandidateOntologyProperty | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT candidate_json FROM candidate_ontology_properties WHERE candidate_id = ?",
                (candidate_id,),
            ).fetchone()
        return CandidateOntologyProperty.model_validate_json(row["candidate_json"]) if row else None

    def list_candidate_ontology_properties(
        self,
        status: CandidateStatus | None = None,
    ) -> list[CandidateOntologyProperty]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT candidate_json FROM candidate_ontology_properties ORDER BY candidate_id"
            ).fetchall()
        candidates = [CandidateOntologyProperty.model_validate_json(row["candidate_json"]) for row in rows]
        if status is not None:
            candidates = [candidate for candidate in candidates if candidate.status == status]
        return candidates

    def update_candidate_ontology_property_status(
        self,
        candidate_id: str,
        status: CandidateStatus,
        reviewer_notes: str = "",
    ) -> CandidateOntologyProperty:
        candidate = self.get_candidate_ontology_property(candidate_id)
        if candidate is None:
            raise ValueError(f"Unknown ontology property candidate: {candidate_id}")
        updated = candidate.model_copy(update={"status": status, "reviewer_notes": reviewer_notes})
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE candidate_ontology_properties
                SET candidate_json = ?
                WHERE candidate_id = ?
                """,
                (json.dumps(updated.model_dump(mode="json"), sort_keys=True), candidate_id),
            )
        self.add_audit_event(
            AuditEvent(
                event_id=f"audit:{uuid4()}",
                event_type="ontology_candidate_reviewed",
                summary=f"Marked ontology property candidate {candidate_id} {status.value}",
                details=updated.model_dump(mode="json"),
            )
        )
        return updated

    @staticmethod
    def _row_to_object(row: sqlite3.Row) -> SpamObject:
        data: dict[str, Any] = {
            "id": row["id"],
            "name": row["name"],
            "type": row["type"],
            "properties": json.loads(row["properties_json"]),
            "source_assertions": json.loads(row["source_assertions_json"]),
            "updated_at": row["updated_at"],
        }
        return SpamObject.model_validate(data)


def _utc_now():
    from datetime import datetime, timezone

    return datetime.now(timezone.utc)

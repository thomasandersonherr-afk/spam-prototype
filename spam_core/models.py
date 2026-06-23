from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class StrictBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PropertyValueType(str, Enum):
    STRING = "string"
    NUMBER = "number"
    INTEGER = "integer"
    BOOLEAN = "boolean"


class PropertyStatus(str, Enum):
    APPROVED = "approved"
    CANDIDATE = "candidate"


class ReviewDecisionStatus(str, Enum):
    APPROVED = "approved"
    DENIED = "denied"
    REJECTED = "rejected"
    NEEDS_MORE_INFO = "needs_more_info"


class CandidateStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"


class CandidateType(str, Enum):
    PROPERTY_UPDATE = "property_update"
    RELATIONSHIP = "relationship"


class ObjectTypeDefinition(StrictBaseModel):
    description: str
    allowed_properties: list[str] = Field(default_factory=list)


class PropertyDefinition(StrictBaseModel):
    data_dictionary_id: str
    display_name: str
    value_type: PropertyValueType
    status: PropertyStatus
    unit: str | None = None
    aliases: list[str] = Field(default_factory=list)


class RelationshipTypeDefinition(StrictBaseModel):
    description: str
    allowed_source_types: list[str] = Field(default_factory=list)
    allowed_target_types: list[str] = Field(default_factory=list)


class OntologyConfig(StrictBaseModel):
    object_types: dict[str, ObjectTypeDefinition]
    properties: dict[str, PropertyDefinition]
    relationships: dict[str, RelationshipTypeDefinition] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_references(self) -> "OntologyConfig":
        object_type_names = set(self.object_types)
        property_names = set(self.properties)

        for object_type, definition in self.object_types.items():
            missing = set(definition.allowed_properties) - property_names
            if missing:
                raise ValueError(f"{object_type} references unknown properties: {sorted(missing)}")

        for relationship_name, definition in self.relationships.items():
            missing_sources = set(definition.allowed_source_types) - object_type_names
            missing_targets = set(definition.allowed_target_types) - object_type_names
            if missing_sources or missing_targets:
                raise ValueError(
                    f"{relationship_name} references unknown object types: "
                    f"sources={sorted(missing_sources)}, targets={sorted(missing_targets)}"
                )

        ids = [definition.data_dictionary_id for definition in self.properties.values()]
        duplicates = sorted({item for item in ids if ids.count(item) > 1})
        if duplicates:
            raise ValueError(f"Duplicate data dictionary IDs: {duplicates}")
        return self

    def property_name_for_dictionary_id(self, data_dictionary_id: str) -> str | None:
        for name, definition in self.properties.items():
            if definition.data_dictionary_id == data_dictionary_id:
                return name
        return None

    def validate_property_value(self, property_name: str, value: Any) -> Any:
        definition = self.properties[property_name]
        if definition.value_type == PropertyValueType.STRING:
            if not isinstance(value, str):
                raise ValueError(f"{property_name} must be a string")
            return value
        if definition.value_type == PropertyValueType.INTEGER:
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{property_name} must be an integer")
            return value
        if definition.value_type == PropertyValueType.NUMBER:
            if not isinstance(value, int | float) or isinstance(value, bool):
                raise ValueError(f"{property_name} must be a number")
            return value
        if definition.value_type == PropertyValueType.BOOLEAN:
            if not isinstance(value, bool):
                raise ValueError(f"{property_name} must be a boolean")
            return value
        return value


class AppSettings(StrictBaseModel):
    name: str
    environment: str
    database_path: str


class LlmSettings(StrictBaseModel):
    provider: str
    base_url: str
    model: str
    temperature: float = Field(ge=0)


class PathSettings(StrictBaseModel):
    mock_meped_articles: str
    mock_reports: str
    outputs: str


class SettingsConfig(StrictBaseModel):
    app: AppSettings
    llm: LlmSettings
    paths: PathSettings


class SourceConfig(StrictBaseModel):
    source_type: Literal["structured", "unstructured"]
    enabled: bool
    adapter: str
    description: str
    lookback_hours: int | None = Field(default=None, ge=1)


class SourcesConfig(StrictBaseModel):
    sources: dict[str, SourceConfig]


class PropertyAssertion(StrictBaseModel):
    name: str
    value: Any
    source_id: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class SourceAssertion(StrictBaseModel):
    source_name: str
    source_id: str
    ingested_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    evidence_span: str = ""
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    approved_at: datetime | None = None
    reviewer: str | None = None
    note: str = ""


class SpamObject(StrictBaseModel):
    id: str
    name: str
    type: str
    properties: dict[str, Any] = Field(default_factory=dict)
    source_assertions: list[SourceAssertion] = Field(default_factory=list)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @field_validator("id", "name", "type")
    @classmethod
    def require_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value

    def validate_against(self, ontology: OntologyConfig) -> "SpamObject":
        if self.type not in ontology.object_types:
            raise ValueError(f"Unknown object type: {self.type}")

        allowed = set(ontology.object_types[self.type].allowed_properties)
        extra = set(self.properties) - allowed
        if extra:
            raise ValueError(f"{self.type} does not allow properties: {sorted(extra)}")

        for property_name, value in self.properties.items():
            ontology.validate_property_value(property_name, value)
        return self


class Relationship(StrictBaseModel):
    id: str
    type: str
    source_object_id: str
    source_object_type: str
    target_object_id: str
    target_object_type: str
    source_id: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)

    def validate_against(self, ontology: OntologyConfig) -> "Relationship":
        if self.type not in ontology.relationships:
            raise ValueError(f"Unknown relationship type: {self.type}")
        definition = ontology.relationships[self.type]
        if self.source_object_type not in definition.allowed_source_types:
            raise ValueError(f"{self.type} does not allow source type {self.source_object_type}")
        if self.target_object_type not in definition.allowed_target_types:
            raise ValueError(f"{self.type} does not allow target type {self.target_object_type}")
        return self


class CandidateUpdate(StrictBaseModel):
    candidate_id: str
    candidate_type: CandidateType = CandidateType.PROPERTY_UPDATE
    source_name: str
    source_id: str
    object_id: str | None = None
    object_name: str
    object_type: str
    proposed_properties: dict[str, Any] = Field(default_factory=dict)
    proposed_relationship: Relationship | None = None
    existing_value: Any = None
    evidence_span: str = ""
    recommended_action: str = "Review before applying."
    conflict: bool = False
    status: CandidateStatus = CandidateStatus.PENDING
    reviewer_notes: str = ""
    rationale: str
    confidence: float = Field(ge=0.0, le=1.0)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def validate_against(self, ontology: OntologyConfig) -> "CandidateUpdate":
        if self.candidate_type == CandidateType.PROPERTY_UPDATE:
            SpamObject(
                id=self.object_id or "candidate",
                name=self.object_name,
                type=self.object_type,
                properties=self.proposed_properties,
            ).validate_against(ontology)
        if self.candidate_type == CandidateType.RELATIONSHIP:
            if self.proposed_relationship is None:
                raise ValueError("Relationship candidates require proposed_relationship")
            self.proposed_relationship.validate_against(ontology)
        return self


class ReviewDecision(StrictBaseModel):
    candidate_id: str
    status: ReviewDecisionStatus
    reviewer: str
    notes: str = ""
    decided_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class AuditEvent(StrictBaseModel):
    event_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: str
    actor: str = "local_user"
    summary: str
    details: dict[str, Any] = Field(default_factory=dict)


class CandidateOntologyProperty(StrictBaseModel):
    candidate_id: str
    property_name: str
    display_name: str
    object_type: str
    value_type: PropertyValueType
    unit: str = ""
    reason: str
    status: CandidateStatus = CandidateStatus.PENDING
    reviewer_notes: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ExportFieldConfig(StrictBaseModel):
    column_name: str
    source: str


class ExportConfigBase(StrictBaseModel):
    export_id: str
    description: str
    object_types: list[str]
    file_name: str = ""
    file_path: str = ""


class CsvExportConfig(ExportConfigBase):
    format: Literal["csv"]
    fields: list[ExportFieldConfig]


class IncludeExportConfig(ExportConfigBase):
    format: Literal["json", "jsonl"]
    include: dict[str, bool] = Field(default_factory=dict)


class SysmlObjectMapping(StrictBaseModel):
    sysml_kind: str
    sysml_type_name: str


class SysmlPropertyMapping(StrictBaseModel):
    sysml_kind: str
    sysml_name: str
    value_type: str
    unit: str | None = None


class SysmlExportConfig(ExportConfigBase):
    format: Literal["sysml"]
    package_name: str
    object_mappings: dict[str, SysmlObjectMapping]
    property_mappings: dict[str, SysmlPropertyMapping]


ExportConfig = CsvExportConfig | IncludeExportConfig | SysmlExportConfig

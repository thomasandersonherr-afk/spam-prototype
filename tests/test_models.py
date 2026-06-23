import pytest
from pydantic import ValidationError

from spam_core.config_loader import load_ontology
from spam_core.models import CandidateUpdate, Relationship, SpamObject


def test_spam_object_validates_against_ontology() -> None:
    ontology = load_ontology()
    obj = SpamObject(
        id="radar:test",
        name="TEST RADAR",
        type="Radar",
        properties={"rf_band": "VHF", "max_range_km": 100},
    )

    assert obj.validate_against(ontology) is obj


def test_spam_object_rejects_property_not_allowed_for_type() -> None:
    ontology = load_ontology()
    obj = SpamObject(
        id="radar:test",
        name="TEST RADAR",
        type="Radar",
        properties={"mobility": "tracked"},
    )

    with pytest.raises(ValueError, match="does not allow properties"):
        obj.validate_against(ontology)


def test_spam_object_rejects_wrong_property_value_type() -> None:
    ontology = load_ontology()
    obj = SpamObject(
        id="radar:test",
        name="TEST RADAR",
        type="Radar",
        properties={"max_range_km": "far"},
    )

    with pytest.raises(ValueError, match="must be a number"):
        obj.validate_against(ontology)


def test_relationship_validates_allowed_types() -> None:
    ontology = load_ontology()
    relationship = Relationship(
        id="rel-1",
        type="part_of",
        source_object_id="radar:test",
        source_object_type="Radar",
        target_object_id="threat:test",
        target_object_type="ThreatSystem",
        source_id="unit-test",
    )

    assert relationship.validate_against(ontology) is relationship


def test_candidate_update_requires_confidence_range() -> None:
    with pytest.raises(ValidationError):
        CandidateUpdate(
            candidate_id="cand-1",
            source_name="MOCK_REPORT_STREAM",
            source_id="report-1",
            object_name="TEST RADAR",
            object_type="Radar",
            proposed_properties={},
            rationale="Synthetic test candidate.",
            confidence=1.5,
        )

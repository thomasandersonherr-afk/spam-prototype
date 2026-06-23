from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.models import CandidateStatus, CandidateType, CandidateUpdate, ReviewDecision, ReviewDecisionStatus
from spam_core.pipelines.candidate_review import apply_review_decision
from spam_core.pipelines.structured_ingest import run_structured_ingest
from spam_core.pipelines.unstructured_ingest import run_unstructured_ingest_candidate_only


def test_approved_candidate_updates_mock_store() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)
    candidate = CandidateUpdate(
        candidate_id="cand-1",
        source_name="MOCK_REPORT_STREAM",
        source_id="report-1",
        object_id="radar:spoon-rest-mock",
        object_name="SPOON REST MOCK",
        object_type="Radar",
        proposed_properties={"rf_band": "Synthetic"},
        rationale="Synthetic report mentioned this property.",
        confidence=0.7,
    )
    decision = ReviewDecision(
        candidate_id="cand-1",
        status=ReviewDecisionStatus.APPROVED,
        reviewer="unit-test",
    )

    obj = apply_review_decision(candidate, decision, store)

    assert obj is not None
    assert store.get_object("radar:spoon-rest-mock").properties["rf_band"] == "Synthetic"


def test_mock_reports_create_deterministic_candidates() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)

    candidates = run_unstructured_ingest_candidate_only(store=store)

    assert len(candidates) == 3
    assert {candidate.candidate_type for candidate in candidates} == {
        CandidateType.PROPERTY_UPDATE,
        CandidateType.RELATIONSHIP,
    }
    range_candidate = store.get_candidate("cand:report_002:flat-face-range-conflict")
    assert range_candidate is not None
    assert range_candidate.proposed_properties == {"max_range_km": 190}
    assert range_candidate.existing_value == 180
    assert range_candidate.conflict is True
    assert range_candidate.confidence == 0.66
    assert range_candidate.status == CandidateStatus.PENDING


def test_mock_report_generation_does_not_duplicate_pending_candidates() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)

    first = run_unstructured_ingest_candidate_only(store=store, report_file="report_001.txt")
    second = run_unstructured_ingest_candidate_only(store=store, report_file="report_001.txt")

    assert len(first) == 2
    assert len(second) == 2
    assert len(store.list_candidates(CandidateStatus.PENDING)) == 2


def test_approving_mock_property_candidate_updates_object() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)
    run_unstructured_ingest_candidate_only(store=store)
    candidate = store.get_candidate("cand:report_001:spoon-rest-track-capacity")
    assert candidate is not None

    apply_review_decision(
        candidate,
        ReviewDecision(
            candidate_id=candidate.candidate_id,
            status=ReviewDecisionStatus.APPROVED,
            reviewer="unit-test",
        ),
        store,
    )

    obj = store.get_object("radar:spoon-rest-mock")
    assert obj is not None
    assert obj.properties["simultaneous_track_capacity"] == 24
    assert store.get_candidate(candidate.candidate_id).status == CandidateStatus.APPROVED
    assertion = obj.source_assertions[-1]
    assert assertion.source_id == "report_001.txt"
    assert assertion.evidence_span == "tracking up to 24 targets simultaneously"
    assert assertion.confidence == 0.78
    assert assertion.reviewer == "unit-test"


def test_approving_relationship_candidate_creates_relationship() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)
    run_unstructured_ingest_candidate_only(store=store, report_file="report_001.txt")
    candidate = store.get_candidate("cand:report_001:spoon-rest-cues-flat-face")
    assert candidate is not None

    store.approve_candidate(candidate.candidate_id, reviewer="unit-test", notes="Looks plausible.")

    relationships = store.list_relationships()
    assert len(relationships) == 1
    assert relationships[0].type == "cues"
    assert relationships[0].source_object_id == "radar:spoon-rest-mock"
    assert relationships[0].target_object_id == "radar:flat-face-mock"
    assert store.get_candidate(candidate.candidate_id).status == CandidateStatus.APPROVED


def test_denying_candidate_does_not_update_object() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)
    run_unstructured_ingest_candidate_only(store=store, report_file="report_002.txt")
    candidate = store.get_candidate("cand:report_002:flat-face-range-conflict")
    assert candidate is not None

    store.deny_candidate(candidate.candidate_id, reviewer="unit-test", notes="Keep structured value.")

    obj = store.get_object("radar:flat-face-mock")
    assert obj.properties["max_range_km"] == 180
    denied = store.get_candidate(candidate.candidate_id)
    assert denied.status == CandidateStatus.DENIED
    assert denied.reviewer_notes == "Keep structured value."


def test_manual_property_edit_updates_object_and_audit() -> None:
    store = MockIntelbookAdapter(":memory:")
    run_structured_ingest(store=store)

    store.update_property(
        object_id="radar:flat-face-mock",
        property_name="max_range_km",
        value=181,
        source_name="MANUAL_EDIT",
        source_id="manual_edit",
        evidence_span="Manual demo correction.",
        reviewer="unit-test",
        note="Manual demo correction.",
    )

    obj = store.get_object("radar:flat-face-mock")
    assert obj.properties["max_range_km"] == 181
    assert any(event.event_type == "manual_property_update" for event in store.list_audit_events())

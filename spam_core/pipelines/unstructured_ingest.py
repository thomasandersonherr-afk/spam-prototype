from __future__ import annotations

from pathlib import Path

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.config_loader import PROJECT_ROOT, load_settings
from spam_core.models import CandidateType, CandidateUpdate, Relationship
from spam_core.pipelines.structured_ingest import make_object_id


def run_unstructured_ingest_candidate_only(
    reports_dir: str | Path | None = None,
    store: MockIntelbookAdapter | None = None,
    report_file: str | None = None,
) -> list[CandidateUpdate]:
    """Create deterministic mock candidates without directly updating objects.

    Unstructured ingest intentionally returns candidate updates only and does not
    write to the object store.
    """
    settings = load_settings()
    reports_path = _resolve_path(reports_dir or settings.paths.mock_reports)
    candidates: list[CandidateUpdate] = []

    paths = sorted(reports_path.glob("*.txt"))
    if report_file is not None:
        paths = [path for path in paths if path.name == report_file]

    for path in paths:
        text = path.read_text(encoding="utf-8-sig")
        if path.name == "report_001.txt":
            candidates.extend(_report_001_candidates(path.name, text))
        if path.name == "report_002.txt":
            candidates.append(_report_002_candidate(path.name, text, store))

    if store is not None:
        candidates = [store.create_candidate(candidate) for candidate in candidates]
    return candidates


def _report_001_candidates(source_id: str, text: str) -> list[CandidateUpdate]:
    spoon_rest_id = make_object_id("Radar", "SPOON REST MOCK")
    flat_face_id = make_object_id("Radar", "FLAT FACE MOCK")
    return [
        CandidateUpdate(
            candidate_id="cand:report_001:spoon-rest-track-capacity",
            candidate_type=CandidateType.PROPERTY_UPDATE,
            source_name="MOCK_REPORT_STREAM",
            source_id=source_id,
            object_id=spoon_rest_id,
            object_name="SPOON REST MOCK",
            object_type="Radar",
            proposed_properties={"simultaneous_track_capacity": 24},
            evidence_span="tracking up to 24 targets simultaneously",
            recommended_action="Approve if analyst accepts report-derived track capacity.",
            rationale="Synthetic report states a simultaneous target tracking capacity.",
            confidence=0.78,
        ),
        CandidateUpdate(
            candidate_id="cand:report_001:spoon-rest-cues-flat-face",
            candidate_type=CandidateType.RELATIONSHIP,
            source_name="MOCK_REPORT_STREAM",
            source_id=source_id,
            object_id=spoon_rest_id,
            object_name="SPOON REST MOCK",
            object_type="Radar",
            proposed_relationship=Relationship(
                id="rel:spoon-rest-cues-flat-face",
                type="cues",
                source_object_id=spoon_rest_id,
                source_object_type="Radar",
                target_object_id=flat_face_id,
                target_object_type="Radar",
                source_id=source_id,
                confidence=0.67,
            ),
            evidence_span="may cue the FLAT FACE MOCK radar",
            recommended_action="Approve only if the cueing relationship is useful for the demo scenario.",
            rationale="Synthetic report suggests a cueing relationship.",
            confidence=0.70,
        ),
    ]


def _report_002_candidate(
    source_id: str,
    text: str,
    store: MockIntelbookAdapter | None,
) -> CandidateUpdate:
    object_id = make_object_id("Radar", "FLAT FACE MOCK")
    existing_value = None
    if store is not None:
        obj = store.get_object(object_id)
        if obj is not None:
            existing_value = obj.properties.get("max_range_km")

    return CandidateUpdate(
        candidate_id="cand:report_002:flat-face-range-conflict",
        candidate_type=CandidateType.PROPERTY_UPDATE,
        source_name="MOCK_REPORT_STREAM",
        source_id=source_id,
        object_id=object_id,
        object_name="FLAT FACE MOCK",
        object_type="Radar",
        proposed_properties={"max_range_km": 190},
        existing_value=existing_value,
        evidence_span="possible detection range of 190 kilometers",
        recommended_action="Review as a conflict before approving.",
        conflict=existing_value is not None and existing_value != 190,
        rationale="Synthetic report proposes a range that differs from the structured value.",
        confidence=0.66,
    )


def _resolve_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate

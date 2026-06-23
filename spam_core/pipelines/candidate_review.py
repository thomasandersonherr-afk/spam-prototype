from __future__ import annotations

from spam_core.adapters.mock_intelbook import MockIntelbookAdapter
from spam_core.models import (
    CandidateUpdate,
    ReviewDecision,
    ReviewDecisionStatus,
    SpamObject,
)


def apply_review_decision(
    candidate: CandidateUpdate,
    decision: ReviewDecision,
    store: MockIntelbookAdapter,
) -> SpamObject | None:
    if candidate.candidate_id != decision.candidate_id:
        raise ValueError("Decision candidate_id does not match candidate")
    if store.get_candidate(candidate.candidate_id) is None:
        store.upsert_candidate(candidate)
    if decision.status != ReviewDecisionStatus.APPROVED:
        store.deny_candidate(candidate.candidate_id, reviewer=decision.reviewer, notes=decision.notes)
        return None

    result = store.approve_candidate(
        candidate.candidate_id,
        reviewer=decision.reviewer,
        notes=decision.notes,
    )
    if not isinstance(result, SpamObject):
        return None
    return result

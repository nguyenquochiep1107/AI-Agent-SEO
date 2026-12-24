"""Workflow transition guards for the core engine."""

from __future__ import annotations

from .models import WorkflowState


class IllegalTransition(ValueError):
    """Raised when a workflow state transition is not allowed."""


_RECOVERY = {
    WorkflowState.BLOCKED_TARGET,
    WorkflowState.BLOCKED_ACCOUNT,
    WorkflowState.BLOCKED_PLACEMENT,
    WorkflowState.COMMUNITY_RULES_REVIEW,
    WorkflowState.DUPLICATE_CONTENT,
    WorkflowState.LINK_NEEDS_REVIEW,
    WorkflowState.RATE_LIMITED,
    WorkflowState.API_PERMISSION_REQUIRED,
    WorkflowState.MODERATION_PENDING,
    WorkflowState.PUBLISH_FAILED,
    WorkflowState.READBACK_FAILED,
    WorkflowState.POST_REMOVED,
    WorkflowState.WRITEBACK_PENDING,
    WorkflowState.APPROVAL_EXPIRED,
    WorkflowState.APPROVAL_REVOKED,
    WorkflowState.POLICY_NEEDS_REVIEW,
    WorkflowState.PUBLISH_OUTCOME_UNKNOWN,
    WorkflowState.READBACK_MISMATCH,
    WorkflowState.VISIBILITY_UNKNOWN,
}


_TRANSITIONS = {
    WorkflowState.INPUT: {WorkflowState.TARGET_VERIFIED, WorkflowState.BLOCKED_TARGET, WorkflowState.CANCELLED},
    WorkflowState.TARGET_VERIFIED: {WorkflowState.PLACEMENT_APPROVED, WorkflowState.BLOCKED_PLACEMENT, WorkflowState.LINK_NEEDS_REVIEW, WorkflowState.CANCELLED},
    WorkflowState.PLACEMENT_APPROVED: {WorkflowState.DRAFT_READY, WorkflowState.BLOCKED_ACCOUNT, WorkflowState.BLOCKED_PLACEMENT, WorkflowState.POLICY_NEEDS_REVIEW},
    WorkflowState.DRAFT_READY: {WorkflowState.HUMAN_REVIEW, WorkflowState.DUPLICATE_CONTENT, WorkflowState.LINK_NEEDS_REVIEW, WorkflowState.POLICY_NEEDS_REVIEW},
    WorkflowState.HUMAN_REVIEW: {WorkflowState.APPROVED, WorkflowState.APPROVAL_EXPIRED, WorkflowState.APPROVAL_REVOKED, WorkflowState.CANCELLED},
    WorkflowState.APPROVED: {WorkflowState.SCHEDULED_LOCAL, WorkflowState.PUBLISHING, WorkflowState.APPROVAL_EXPIRED, WorkflowState.APPROVAL_REVOKED, WorkflowState.POLICY_NEEDS_REVIEW},
    WorkflowState.SCHEDULED_LOCAL: {WorkflowState.PUBLISHING, WorkflowState.APPROVAL_EXPIRED, WorkflowState.CANCELLED},
    WorkflowState.PUBLISHING: {WorkflowState.PUBLISHED_VERIFIED, WorkflowState.PUBLISH_OUTCOME_UNKNOWN, WorkflowState.PUBLISH_FAILED, WorkflowState.READBACK_FAILED, WorkflowState.READBACK_MISMATCH, WorkflowState.MODERATION_PENDING, WorkflowState.API_PERMISSION_REQUIRED},
    WorkflowState.PUBLISHED_VERIFIED: {WorkflowState.MONITORING, WorkflowState.WRITEBACK_PENDING, WorkflowState.VISIBILITY_UNKNOWN},
    WorkflowState.MONITORING: {WorkflowState.POST_REMOVED, WorkflowState.MODERATION_PENDING, WorkflowState.VISIBILITY_UNKNOWN, WorkflowState.WRITEBACK_PENDING},
}
for _state in _RECOVERY:
    _TRANSITIONS[_state] = {WorkflowState.INPUT, WorkflowState.CANCELLED, WorkflowState.TARGET_VERIFIED}
_TRANSITIONS[WorkflowState.CANCELLED] = set()


def allowed_transitions(state: WorkflowState) -> frozenset[WorkflowState]:
    return frozenset(_TRANSITIONS.get(state, set()))


def transition(current: WorkflowState, target: WorkflowState) -> WorkflowState:
    if target not in allowed_transitions(current):
        raise IllegalTransition(f"illegal workflow transition: {current.value} -> {target.value}")
    return target

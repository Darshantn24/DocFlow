
from enum import Enum

from pydantic import BaseModel, ConfigDict

from docflow.validation import (
    ValidationResult,
    ValidationStatus,
    ValidationSeverity,
)


class RoutingDecision(str, Enum):
    AUTO_ACCEPT = "auto_accept"
    HUMAN_REVIEW = "human_review"
    ESCALATE = "escalate"


class RoutingResult(BaseModel):

    model_config = ConfigDict(extra="forbid")

    decision: RoutingDecision
    reason: str
    confidence: float | None = None



ESSENTIAL_RULES = {"V1", "V3", "V9", "V11", "V13"}


def route_document(
    results: list[ValidationResult],
    confidence: float | None,
    high_threshold: float = 0.95,
    low_threshold: float = 0.70,
) -> RoutingResult:

    # 1. Any failed error requires human review
    failed_errors = [
        result for result in results
        if result.status == ValidationStatus.FAILED
        and result.severity == ValidationSeverity.ERROR
    ]

    if failed_errors:
        return RoutingResult(
            decision=RoutingDecision.HUMAN_REVIEW,
            reason="One or more validation errors were detected.",
            confidence=confidence
        )

    # 2. Failed warnings require escalation
    failed_warnings = [
        result for result in results
        if result.status == ValidationStatus.FAILED
        and result.severity == ValidationSeverity.WARNING
    ]

    if failed_warnings:
        return RoutingResult(
            decision=RoutingDecision.ESCALATE,
            reason="One or more validation warnings require escalation.",
            confidence=confidence
        )

    # 3. Essential skipped checks require review
    skipped_essential = [
        result for result in results
        if result.rule_id in ESSENTIAL_RULES
        and result.status == ValidationStatus.SKIPPED
    ]

    if skipped_essential:
        return RoutingResult(
            decision=RoutingDecision.HUMAN_REVIEW,
            reason="An essential validation was skipped.",
            confidence=confidence
        )

    # 4. Missing confidence requires review
    if confidence is None:
        return RoutingResult(
            decision=RoutingDecision.HUMAN_REVIEW,
            reason="Confidence score is unavailable.",
            confidence=None
        )

    # 5. Confidence-based routing
    if confidence >= high_threshold:
        return RoutingResult(
            decision=RoutingDecision.AUTO_ACCEPT,
            reason="Validation passed and confidence is high.",
            confidence=confidence
        )

    if confidence < low_threshold:
        return RoutingResult(
            decision=RoutingDecision.ESCALATE,
            reason="Confidence is too low for automatic acceptance.",
            confidence=confidence
        )

    return RoutingResult(
        decision=RoutingDecision.HUMAN_REVIEW,
        reason="Confidence is below the automatic acceptance threshold.",
        confidence=confidence
    )

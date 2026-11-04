
import pytest

from docflow.routing import (
    route_document,
    RoutingDecision,
)
from docflow.validation import (
    ValidationResult,
    ValidationStatus,
    ValidationSeverity,
)


def make_result(rule_id="V3", status=ValidationStatus.PASSED,
                severity=ValidationSeverity.ERROR):

    return ValidationResult(
        rule_id=rule_id,
        rule_name="Test validation",
        status=status,
        severity=severity,
        message="Test message"
    )


def test_high_confidence_auto_accept():
    result = route_document([make_result()], 0.98)

    assert result.decision == RoutingDecision.AUTO_ACCEPT


def test_medium_confidence_human_review():
    result = route_document([make_result()], 0.85)

    assert result.decision == RoutingDecision.HUMAN_REVIEW


def test_low_confidence_escalation():
    result = route_document([make_result()], 0.50)

    assert result.decision == RoutingDecision.ESCALATE


def test_failed_error_requires_review():
    result = route_document(
        [make_result(status=ValidationStatus.FAILED)],
        0.99
    )

    assert result.decision == RoutingDecision.HUMAN_REVIEW


def test_failed_warning_requires_escalation():
    result = route_document(
        [make_result(
            status=ValidationStatus.FAILED,
            severity=ValidationSeverity.WARNING
        )],
        0.99
    )

    assert result.decision == RoutingDecision.ESCALATE


def test_skipped_essential_rule_requires_review():
    result = route_document(
        [make_result(
            rule_id="V9",
            status=ValidationStatus.SKIPPED
        )],
        0.99
    )

    assert result.decision == RoutingDecision.HUMAN_REVIEW


def test_missing_confidence_requires_review():
    result = route_document([make_result()], None)

    assert result.decision == RoutingDecision.HUMAN_REVIEW


def test_nonessential_skipped_rule_does_not_block_acceptance():
    result = route_document(
        [make_result(
            rule_id="V4",
            status=ValidationStatus.SKIPPED
        )],
        0.98
    )

    assert result.decision == RoutingDecision.AUTO_ACCEPT

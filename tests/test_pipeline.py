
from decimal import Decimal

from docflow.pipeline import process_invoice
from docflow.routing import RoutingDecision
from docflow.validation import ValidationStatus


def test_process_valid_invoice(invoice_factory):

    invoice = invoice_factory()

    # Add evidence required by V13
    for field in [
        invoice.invoice_number,
        invoice.invoice_date,
        invoice.currency,
        invoice.subtotal,
        invoice.tax,
        invoice.total,
    ]:
        field.evidence_text = str(field.value)

    result = process_invoice(invoice, confidence=0.99)

    assert result.document_type == "invoice"
    assert len(result.validation_results) == 17
    assert result.routing_result.decision == RoutingDecision.AUTO_ACCEPT


def test_process_invoice_with_financial_error(invoice_factory):

    invoice = invoice_factory(
        tax=Decimal("-10.00"),
        total=Decimal("9990.00")
    )

    result = process_invoice(invoice, confidence=0.99)

    assert result.routing_result.decision == RoutingDecision.HUMAN_REVIEW


def test_process_invoice_with_low_confidence(invoice_factory):

    invoice = invoice_factory()

    # Provide evidence so V13 passes
    for field in [
        invoice.invoice_number,
        invoice.invoice_date,
        invoice.currency,
        invoice.subtotal,
        invoice.tax,
        invoice.total,
    ]:
        field.evidence_text = str(field.value)

    result = process_invoice(invoice, confidence=0.50)

    assert result.routing_result.decision == RoutingDecision.ESCALATE


def test_process_invoice_with_missing_tax(invoice_factory):

    invoice = invoice_factory(tax=None)

    result = process_invoice(invoice, confidence=0.99)

    assert result.routing_result.decision == RoutingDecision.HUMAN_REVIEW

    skipped = [
        item for item in result.validation_results
        if item.status == ValidationStatus.SKIPPED
    ]

    assert len(skipped) > 0

from datetime import date
from docflow.enums import FieldStatus
from docflow.enums import Provenance
from docflow.models import FieldMetadata
from docflow.validation import validate_invoice_date
from docflow.validation import (
    ValidationResult,
    ValidationStatus,
    ValidationSeverity,
)
from docflow.validation import validate_currency
from decimal import Decimal
from docflow.validation import validate_financial_amounts
from docflow.validation import validate_invoice_total
from docflow.validation import validate_required_fields
from docflow.validation import validate_evidence
from docflow.validation import validate_invoice

def test_create_passed_validation_result():

    result = ValidationResult(
        rule_id="V3",
        rule_name="Currency validation",
        status=ValidationStatus.PASSED,
        severity=ValidationSeverity.ERROR,
        message="Currency code is valid.",
    )

    assert result.rule_id == "V3"
    assert result.status == ValidationStatus.PASSED
    assert result.severity == ValidationSeverity.ERROR
    assert result.message == "Currency code is valid."


def test_invoice_date_valid():

    invoice = create_test_invoice()

    result = validate_invoice_date(invoice)

    assert result.status == ValidationStatus.PASSED
    assert result.rule_id == "V1"


def test_invoice_date_missing():

    invoice = create_test_invoice()

    invoice.invoice_date = FieldMetadata[date](
        value=None,
        status=FieldStatus.ABSENT,
        provenance=Provenance.NONE
    )

    result = validate_invoice_date(invoice)

    assert result.status == ValidationStatus.SKIPPED


def test_invoice_date_in_future():

    invoice = create_test_invoice()

    invoice.invoice_date = FieldMetadata[date](
        value=date(2099, 1, 1),
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED
    )

    result = validate_invoice_date(invoice)

    assert result.status == ValidationStatus.FAILED
    assert result.severity == ValidationSeverity.WARNING

def test_invoice_date_valid(invoice_factory):
    invoice = invoice_factory()

def test_invoice_date_missing(invoice_factory):
    invoice = invoice_factory()

def test_invoice_date_in_future(invoice_factory):
    invoice = invoice_factory()


def test_currency_inr_valid(invoice_factory):
    invoice = invoice_factory()

    result = validate_currency(invoice)

    assert result.status == ValidationStatus.PASSED
    assert result.rule_id == "V3"


def test_currency_usd_valid(invoice_factory):
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory(
        currency=FieldMetadata[str](
            value="USD",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    result = validate_currency(invoice)

    assert result.status == ValidationStatus.PASSED


def test_currency_lowercase_normalized_for_validation(invoice_factory):
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory(
        currency=FieldMetadata[str](
            value="inr",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    result = validate_currency(invoice)

    assert result.status == ValidationStatus.PASSED
    assert invoice.currency.value == "inr"


def test_invalid_currency_rejected(invoice_factory):
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory(
        currency=FieldMetadata[str](
            value="XYZ",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    result = validate_currency(invoice)

    assert result.status == ValidationStatus.FAILED
    assert result.severity == ValidationSeverity.ERROR


def test_missing_currency_skipped(invoice_factory):
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory(
        currency=FieldMetadata[str](
            value=None,
            status=FieldStatus.ABSENT,
            provenance=Provenance.NONE
        )
    )

    result = validate_currency(invoice)

    assert result.status == ValidationStatus.SKIPPED

def test_all_financial_amounts_valid(invoice_factory):
    results = validate_financial_amounts(invoice_factory())

    assert len(results) == 3
    assert all(r.status == ValidationStatus.PASSED for r in results)


def test_negative_tax_detected(invoice_factory):
    invoice = invoice_factory(
        tax=Decimal("-10.00"),
        total=Decimal("9990.00")
    )

    results = validate_financial_amounts(invoice)

    tax_result = next(r for r in results if r.rule_name == "Tax Validation")

    assert tax_result.status == ValidationStatus.FAILED
    assert tax_result.actual_value == "-10.00"


def test_negative_subtotal_detected(invoice_factory):
    invoice = invoice_factory(
        subtotal=Decimal("-100.00"),
        tax=Decimal("18.00"),
        total=Decimal("-82.00")
    )

    results = validate_financial_amounts(invoice)

    subtotal_result = next(
        r for r in results if r.rule_name == "Subtotal Validation"
    )

    assert subtotal_result.status == ValidationStatus.FAILED


def test_missing_tax_skipped(invoice_factory):
    invoice = invoice_factory(tax=None)

    results = validate_financial_amounts(invoice)

    tax_result = next(r for r in results if r.rule_name == "Tax Validation")

    assert tax_result.status == ValidationStatus.SKIPPED


def test_zero_amount_is_valid(invoice_factory):
    invoice = invoice_factory(
        subtotal=Decimal("0.00"),
        tax=Decimal("0.00"),
        total=Decimal("0.00")
    )

    results = validate_financial_amounts(invoice)

    assert all(r.status == ValidationStatus.PASSED for r in results)


def test_invoice_total_correct(invoice_factory):
    result = validate_invoice_total(invoice_factory())
    assert result.status == ValidationStatus.PASSED


def test_invoice_total_mismatch(invoice_factory):
    invoice = invoice_factory(total=Decimal("12000.00"))
    result = validate_invoice_total(invoice)

    assert result.status == ValidationStatus.FAILED
    assert result.actual_value == "12000.00"
    assert result.expected_value == "11800.00"


def test_invoice_total_rounding_tolerance(invoice_factory):
    invoice = invoice_factory(total=Decimal("11800.01"))
    result = validate_invoice_total(invoice)

    assert result.status == ValidationStatus.PASSED


def test_invoice_total_exceeds_rounding_tolerance(invoice_factory):
    invoice = invoice_factory(total=Decimal("11800.02"))
    result = validate_invoice_total(invoice)

    assert result.status == ValidationStatus.FAILED


def test_invoice_total_missing_tax(invoice_factory):
    invoice = invoice_factory(tax=None)
    result = validate_invoice_total(invoice)

    assert result.status == ValidationStatus.SKIPPED

def test_all_required_fields_present(invoice_factory):
    results = validate_required_fields(invoice_factory())

    assert len(results) == 5
    assert all(r.status == ValidationStatus.PASSED for r in results)


def test_missing_invoice_number(invoice_factory):
    invoice = invoice_factory(invoice_number=None)

    results = validate_required_fields(invoice)

    result = next(
        r for r in results if "invoice_number" in r.message
    )

    assert result.status == ValidationStatus.FAILED


def test_missing_invoice_date(invoice_factory):
    from datetime import date
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory()

    invoice.invoice_date = FieldMetadata[date](
        value=None,
        status=FieldStatus.ABSENT,
        provenance=Provenance.NONE
    )

    results = validate_required_fields(invoice)

    result = next(
        r for r in results if "invoice_date" in r.message
    )

    assert result.status == ValidationStatus.FAILED


def test_missing_currency(invoice_factory):
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory(
        currency=FieldMetadata[str](
            value=None,
            status=FieldStatus.ABSENT,
            provenance=Provenance.NONE
        )
    )

    results = validate_required_fields(invoice)

    result = next(
        r for r in results if "currency" in r.message
    )

    assert result.status == ValidationStatus.FAILED


def test_missing_subtotal(invoice_factory):
    from decimal import Decimal
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory()
    invoice.subtotal = FieldMetadata[Decimal](
        value=None,
        status=FieldStatus.ABSENT,
        provenance=Provenance.NONE
    )

    results = validate_required_fields(invoice)

    result = next(
        r for r in results if "subtotal" in r.message
    )

    assert result.status == ValidationStatus.FAILED

def test_missing_evidence_fails(invoice_factory):
    invoice = invoice_factory()

    results = validate_evidence(invoice)

    assert all(r.status == ValidationStatus.FAILED for r in results)


def test_field_with_evidence_passes(invoice_factory):
    invoice = invoice_factory()

    invoice.invoice_number.evidence_text = "Invoice Number: INV-2026-001"

    results = validate_evidence(invoice)

    result = next(r for r in results if "Invoice_Number" in r.rule_name)

    assert result.status == ValidationStatus.PASSED


def test_missing_value_skips_evidence_check(invoice_factory):
    from docflow.enums import FieldStatus, Provenance
    from docflow.models import FieldMetadata

    invoice = invoice_factory()

    invoice.invoice_number = FieldMetadata[str](
        value=None,
        status=FieldStatus.ABSENT,
        provenance=Provenance.NONE
    )

    results = validate_evidence(invoice)

    result = next(r for r in results if "Invoice_Number" in r.rule_name)

    assert result.status == ValidationStatus.SKIPPED



def test_validate_invoice_returns_all_results(invoice_factory):

    results = validate_invoice(invoice_factory())

    assert len(results) == 17

    rule_ids = {result.rule_id for result in results}

    assert rule_ids == {"V1", "V3", "V4", "V9", "V11", "V13"}


def test_validate_invoice_detects_multiple_errors(invoice_factory):

    invoice = invoice_factory(
        subtotal=Decimal("-100.00"),
        tax=Decimal("18.00"),
        total=Decimal("500.00")
    )

    results = validate_invoice(invoice)

    failed_results = [
        result for result in results
        if result.status == ValidationStatus.FAILED
    ]

    assert len(failed_results) >= 2
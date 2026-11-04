import pycountry
from enum import Enum
from pydantic import BaseModel, ConfigDict
from datetime import date
from docflow.invoice import Invoice
from docflow.enums import Provenance

from docflow.enums import FieldStatus
from decimal import Decimal


class ValidationStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ValidationSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


class ValidationResult(BaseModel):

    model_config = ConfigDict(extra="forbid")

    rule_id: str
    rule_name: str

    status: ValidationStatus
    severity: ValidationSeverity

    message: str

    actual_value: str | None = None
    expected_value: str | None = None


def validate_invoice_date(invoice: Invoice) -> ValidationResult:

    invoice_date = invoice.invoice_date.value

    # Case 1: Invoice date is missing
    if invoice_date is None:
        return ValidationResult(
            rule_id="V1",
            rule_name="Invoice Date Validation",
            status=ValidationStatus.SKIPPED,
            severity=ValidationSeverity.ERROR,
            message="Invoice date is missing. Validation skipped."
        )

    # Case 2: Invoice date is in the future
    if invoice_date > date.today():
        return ValidationResult(
            rule_id="V1",
            rule_name="Invoice Date Validation",
            status=ValidationStatus.FAILED,
            severity=ValidationSeverity.WARNING,
            message="Invoice date is in the future.",
            actual_value=str(invoice_date),
            expected_value=f"Date on or before {date.today()}"
        )

    # Case 3: Invoice date is valid
    return ValidationResult(
        rule_id="V1",
        rule_name="Invoice Date Validation",
        status=ValidationStatus.PASSED,
        severity=ValidationSeverity.ERROR,
        message="Invoice date is valid.",
        actual_value=str(invoice_date)
    )



def validate_currency(invoice: Invoice) -> ValidationResult:

    currency_field = invoice.currency

    # Case 1: Currency is missing
    if currency_field.value is None:
        return ValidationResult(
            rule_id="V3",
            rule_name="Currency Validation",
            status=ValidationStatus.SKIPPED,
            severity=ValidationSeverity.ERROR,
            message="Currency is missing. Validation skipped."
        )

    # Normalize only for validation.
    # Do not modify the original extracted value.
    currency_code = currency_field.value.strip().upper()

    # Case 2: Check ISO 4217 currency code
    currency = pycountry.currencies.get(alpha_3=currency_code)

    if currency is None:
        return ValidationResult(
            rule_id="V3",
            rule_name="Currency Validation",
            status=ValidationStatus.FAILED,
            severity=ValidationSeverity.ERROR,
            message="Invalid ISO 4217 currency code.",
            actual_value=currency_field.value,
            expected_value="Valid ISO 4217 currency code"
        )

    # Case 3: Valid currency
    return ValidationResult(
        rule_id="V3",
        rule_name="Currency Validation",
        status=ValidationStatus.PASSED,
        severity=ValidationSeverity.ERROR,
        message="Currency code is valid.",
        actual_value=currency_field.value,
        expected_value=currency.alpha_3
    )


from decimal import Decimal


def validate_financial_amounts(invoice: Invoice) -> list[ValidationResult]:

    fields = {
        "subtotal": invoice.subtotal,
        "tax": invoice.tax,
        "total": invoice.total
    }

    results = []

    for field_name, field in fields.items():

        if field.value is None:
            results.append(ValidationResult(
                rule_id="V4",
                rule_name=f"{field_name.title()} Validation",
                status=ValidationStatus.SKIPPED,
                severity=ValidationSeverity.ERROR,
                message=f"{field_name.title()} is missing. Validation skipped."
            ))
            continue

        if field.value < Decimal("0"):
            results.append(ValidationResult(
                rule_id="V4",
                rule_name=f"{field_name.title()} Validation",
                status=ValidationStatus.FAILED,
                severity=ValidationSeverity.ERROR,
                message=f"{field_name.title()} cannot be negative.",
                actual_value=str(field.value),
                expected_value="Greater than or equal to 0"
            ))
            continue

        results.append(ValidationResult(
            rule_id="V4",
            rule_name=f"{field_name.title()} Validation",
            status=ValidationStatus.PASSED,
            severity=ValidationSeverity.ERROR,
            message=f"{field_name.title()} is non-negative.",
            actual_value=str(field.value)
        ))

    return results


def validate_invoice_total(invoice: Invoice) -> ValidationResult:

    subtotal = invoice.subtotal.value
    tax = invoice.tax.value
    total = invoice.total.value

    if subtotal is None or tax is None or total is None:
        return ValidationResult(
            rule_id="V9",
            rule_name="Invoice Total Consistency",
            status=ValidationStatus.SKIPPED,
            severity=ValidationSeverity.ERROR,
            message="Subtotal, tax or total is missing. Validation skipped."
        )

    expected_total = subtotal + tax

    # Allow a small rounding tolerance of one minor currency unit.
    tolerance = Decimal("0.01")

    if abs(expected_total - total) > tolerance:
        return ValidationResult(
            rule_id="V9",
            rule_name="Invoice Total Consistency",
            status=ValidationStatus.FAILED,
            severity=ValidationSeverity.ERROR,
            message="Subtotal plus tax does not match invoice total.",
            actual_value=str(total),
            expected_value=str(expected_total)
        )

    return ValidationResult(
        rule_id="V9",
        rule_name="Invoice Total Consistency",
        status=ValidationStatus.PASSED,
        severity=ValidationSeverity.ERROR,
        message="Invoice total is consistent.",
        actual_value=str(total),
        expected_value=str(expected_total)
    )


def validate_required_fields(invoice: Invoice) -> list[ValidationResult]:

    required_fields = {
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date,
        "currency": invoice.currency,
        "subtotal": invoice.subtotal,
        "total": invoice.total
    }

    results = []

    for field_name, field in required_fields.items():

        if field.value is None:
            results.append(ValidationResult(
                rule_id="V11",
                rule_name=f"{field_name.title()} Required",
                status=ValidationStatus.FAILED,
                severity=ValidationSeverity.ERROR,
                message=f"Required field '{field_name}' is missing."
            ))
        else:
            results.append(ValidationResult(
                rule_id="V11",
                rule_name=f"{field_name.title()} Required",
                status=ValidationStatus.PASSED,
                severity=ValidationSeverity.ERROR,
                message=f"Required field '{field_name}' is present.",
                actual_value=str(field.value)
            ))

    return results


def validate_evidence(invoice: Invoice) -> list[ValidationResult]:

    fields = {
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date,
        "currency": invoice.currency,
        "subtotal": invoice.subtotal,
        "tax": invoice.tax,
        "total": invoice.total
    }

    results = []

    for field_name, field in fields.items():

        if field.value is None:
            results.append(ValidationResult(
                rule_id="V13",
                rule_name=f"{field_name.title()} Evidence",
                status=ValidationStatus.SKIPPED,
                severity=ValidationSeverity.ERROR,
                message=f"{field_name} has no accepted value to verify."
            ))
            continue

        has_provenance = field.provenance in (
            Provenance.EXTRACTED,
            Provenance.INFERRED
        )

        has_evidence = bool(
            field.evidence_text and field.evidence_text.strip()
        )

        if not has_provenance or not has_evidence:
            results.append(ValidationResult(
                rule_id="V13",
                rule_name=f"{field_name.title()} Evidence",
                status=ValidationStatus.FAILED,
                severity=ValidationSeverity.ERROR,
                message=f"{field_name} lacks sufficient evidence."
            ))
            continue

        if (
            field.provenance == Provenance.INFERRED
            and not (field.inference_basis and field.inference_basis.strip())
        ):
            results.append(ValidationResult(
                rule_id="V13",
                rule_name=f"{field_name.title()} Evidence",
                status=ValidationStatus.FAILED,
                severity=ValidationSeverity.ERROR,
                message=f"{field_name} lacks an inference basis."
            ))
            continue

        results.append(ValidationResult(
            rule_id="V13",
            rule_name=f"{field_name.title()} Evidence",
            status=ValidationStatus.PASSED,
            severity=ValidationSeverity.ERROR,
            message=f"{field_name} has supporting evidence."
        ))

    return results


def validate_invoice(invoice: Invoice) -> list[ValidationResult]:

    results = []

    # V1 - Invoice date
    results.append(validate_invoice_date(invoice))

    # V3 - Currency
    results.append(validate_currency(invoice))

    # V4 - Financial amounts
    results.extend(validate_financial_amounts(invoice))

    # V9 - Invoice total consistency
    results.append(validate_invoice_total(invoice))

    # V11 - Required fields
    results.extend(validate_required_fields(invoice))

    # V13 - Evidence and provenance
    results.extend(validate_evidence(invoice))

    return results
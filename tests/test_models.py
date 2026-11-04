import pytest
from pydantic import ValidationError

from docflow.enums import FieldStatus, Provenance
from docflow.models import FieldMetadata

from datetime import date
from decimal import Decimal

from docflow.invoice import Invoice


def create_test_invoice(
    currency=None,
    invoice_number="INV-2026-001",
    subtotal=Decimal("10000.00"),
    tax=Decimal("1800.00"),
    total=Decimal("11800.00")
):

    if currency is None:
        currency = FieldMetadata[str](
            value="INR",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )

    return Invoice(
        invoice_number=FieldMetadata[str](
            value=invoice_number,
            status=(
                FieldStatus.PRESENT
                if invoice_number is not None
                else FieldStatus.ABSENT
            ),
            provenance=(
                Provenance.EXTRACTED
                if invoice_number is not None
                else Provenance.NONE
            )
        ),

        invoice_date=FieldMetadata[date](
            value=date(2026, 11, 4),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),

        currency=currency,

        subtotal=FieldMetadata[Decimal](
            value=subtotal,
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),

        tax=FieldMetadata[Decimal](
            value=tax,
            status=(
                FieldStatus.PRESENT
                if tax is not None
                else FieldStatus.ABSENT
            ),
            provenance=(
                Provenance.EXTRACTED
                if tax is not None
                else Provenance.NONE
            )
        ),

        total=FieldMetadata[Decimal](
            value=total,
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )


def test_valid_confidence():
    metadata = FieldMetadata(
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED,
        confidence=0.95
    )
    assert metadata.confidence == 0.95


def test_confidence_can_be_none():
    metadata = FieldMetadata(
        status=FieldStatus.ABSENT,
        provenance=Provenance.NONE,
        confidence=None
    )
    assert metadata.confidence is None


def test_confidence_zero():
    metadata = FieldMetadata(
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED,
        confidence=0.0
    )
    assert metadata.confidence == 0.0


def test_confidence_one():
    metadata = FieldMetadata(
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED,
        confidence=1.0
    )
    assert metadata.confidence == 1.0


def test_confidence_above_one_rejected():
    with pytest.raises(ValidationError):
        FieldMetadata(
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED,
            confidence=1.5
        )


def test_negative_confidence_rejected():
    with pytest.raises(ValidationError):
        FieldMetadata(
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED,
            confidence=-0.1
        )


def test_field_metadata_values():
    metadata = FieldMetadata(
        value="INV-2026-001",
        raw_text="INV-2026-001",
        evidence_text="Invoice Number: INV-2026-001",
        candidate=None,
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED,
        confidence=0.98,
        source_location="Page 1, x=100, y=200",
        location_note="Top-right corner",
        inference_basis=None
    )

    assert metadata.value == "INV-2026-001"
    assert metadata.raw_text == "INV-2026-001"
    assert metadata.evidence_text == "Invoice Number: INV-2026-001"


def test_candidate_value():
    metadata = FieldMetadata(
        status=FieldStatus.UNREADABLE,
        provenance=Provenance.NONE,
        candidate="INV-2026-001"
    )

    assert metadata.value is None
    assert metadata.candidate == "INV-2026-001"


def test_unexpected_field_rejected():
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        FieldMetadata(
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED,
            unexpected_field="test"
        )


def test_absent_field_cannot_have_value():
    with pytest.raises(ValidationError):
        FieldMetadata(
            value="INV-001",
            status=FieldStatus.ABSENT,
            provenance=Provenance.NONE
        )


def test_absent_field_must_have_none_provenance():
    with pytest.raises(ValidationError):
        FieldMetadata(
            status=FieldStatus.ABSENT,
            provenance=Provenance.EXTRACTED
        )


def test_none_provenance_cannot_have_value():
    with pytest.raises(ValidationError):
        FieldMetadata(
            value="INV-001",
            status=FieldStatus.PRESENT,
            provenance=Provenance.NONE
        )


def test_inferred_value_requires_inference_basis():
    with pytest.raises(ValidationError):
        FieldMetadata(
            value="INR",
            status=FieldStatus.PRESENT,
            provenance=Provenance.INFERRED
        )


def test_inferred_value_with_basis_is_valid():
    metadata = FieldMetadata(
        value="INR",
        status=FieldStatus.PRESENT,
        provenance=Provenance.INFERRED,
        inference_basis="Currency symbol ₹ uniquely identifies INR"
    )

    assert metadata.value == "INR"

def test_candidate_does_not_automatically_become_value():
    metadata = FieldMetadata(
        value=None,
        candidate="INV-2026-001",
        status=FieldStatus.UNREADABLE,
        provenance=Provenance.NONE
    )

    assert metadata.candidate == "INV-2026-001"
    assert metadata.value is None


def test_candidate_can_exist_alongside_accepted_value():
    metadata = FieldMetadata(
        value="INV-2026-001",
        candidate="INV-2026-002",
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED
    )

    assert metadata.value == "INV-2026-001"
    assert metadata.candidate == "INV-2026-002"



def test_create_valid_invoice():

    invoice = Invoice(
        invoice_number=FieldMetadata[str](
            value="INV-2026-001",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        invoice_date=FieldMetadata[date](
            value=date(2026, 11, 4),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        currency=FieldMetadata[str](
            value="INR",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        subtotal=FieldMetadata[Decimal](
            value=Decimal("10000.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        tax=FieldMetadata[Decimal](
            value=Decimal("1800.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        total=FieldMetadata[Decimal](
            value=Decimal("11800.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.invoice_number.value == "INV-2026-001"
    assert invoice.invoice_date.value == date(2026, 11, 4)
    assert invoice.subtotal.value == Decimal("10000.00")
    assert invoice.total.value == Decimal("11800.00")


def test_invoice_total_mismatch_is_preserved():
    invoice = create_test_invoice(
        total=Decimal("12000.00")
    )

    assert invoice.total.value == Decimal("12000.00")
    assert invoice.subtotal.value + invoice.tax.value != invoice.total.value



def test_invoice_total_correct():

    invoice = Invoice(
        invoice_number=FieldMetadata[str](
            value="INV-2026-003",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        invoice_date=FieldMetadata[date](
            value=date(2026, 11, 4),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        currency=FieldMetadata[str](
            value="INR",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        subtotal=FieldMetadata[Decimal](
            value=Decimal("5000.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        tax=FieldMetadata[Decimal](
            value=Decimal("900.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        total=FieldMetadata[Decimal](
            value=Decimal("5900.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.total.value == Decimal("5900.00")


def test_missing_tax_remains_none():

    invoice = Invoice(
        invoice_number=FieldMetadata[str](
            value="INV-2026-004",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        invoice_date=FieldMetadata[date](
            value=date(2026, 11, 4),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        currency=FieldMetadata[str](
            value="INR",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        subtotal=FieldMetadata[Decimal](
            value=Decimal("10000.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        ),
        tax=FieldMetadata[Decimal](
            value=None,
            status=FieldStatus.ABSENT,
            provenance=Provenance.NONE
        ),
        total=FieldMetadata[Decimal](
            value=Decimal("10000.00"),
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.tax.value is None



def test_invoice_missing_number_is_preserved():
    invoice = create_test_invoice(invoice_number=None)

    assert invoice.invoice_number.value is None
    assert invoice.invoice_number.status == FieldStatus.ABSENT

def test_valid_currency_code():
    invoice = create_test_invoice()

    assert invoice.currency.value == "INR"


def test_invalid_currency_format_is_preserved():
    invoice = create_test_invoice(
        currency=FieldMetadata[str](
            value="INDIA",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.currency.value == "INDIA"


def test_currency_code_is_not_normalized_in_model():
    invoice = create_test_invoice(
        currency=FieldMetadata[str](
            value="inr",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.currency.value == "inr"


def test_invalid_iso_currency_is_preserved():
    invoice = create_test_invoice(
        currency=FieldMetadata[str](
            value="XYZ",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.currency.value == "XYZ"


def test_valid_usd_currency():
    invoice = create_test_invoice(
        currency=FieldMetadata[str](
            value="USD",
            status=FieldStatus.PRESENT,
            provenance=Provenance.EXTRACTED
        )
    )

    assert invoice.currency.value == "USD"


def test_negative_subtotal_is_preserved():

    invoice = create_test_invoice(
        subtotal=Decimal("-100.00"),
        tax=Decimal("18.00"),
        total=Decimal("-82.00")
    )

    assert invoice.subtotal.value == Decimal("-100.00")
    assert invoice.total.value == Decimal("-82.00")


def test_negative_tax_is_preserved():
    invoice = create_test_invoice(
        tax=Decimal("-10.00"),
        total=Decimal("90.00")
    )

    assert invoice.tax.value == Decimal("-10.00")



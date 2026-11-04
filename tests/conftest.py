
import pytest

from datetime import date
from decimal import Decimal

from docflow.enums import FieldStatus, Provenance
from docflow.models import FieldMetadata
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


@pytest.fixture
def invoice_factory():
    return create_test_invoice

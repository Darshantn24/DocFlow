from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from docflow.models import FieldMetadata


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    invoice_number: FieldMetadata[str]
    invoice_date: FieldMetadata[date]
    currency: FieldMetadata[str]
    subtotal: FieldMetadata[Decimal]
    tax: FieldMetadata[Decimal]
    total: FieldMetadata[Decimal]

    cgst: FieldMetadata[Decimal] | None = None
    sgst: FieldMetadata[Decimal] | None = None
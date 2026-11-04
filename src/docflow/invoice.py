from datetime import date
from decimal import Decimal

from pydantic import BaseModel

from docflow.models import FieldMetadata

from pydantic import BaseModel, model_validator, field_validator

import pycountry


class Invoice(BaseModel):

    invoice_number: FieldMetadata[str]

    invoice_date: FieldMetadata[date]

    currency: FieldMetadata[str]

    subtotal: FieldMetadata[Decimal]

    tax: FieldMetadata[Decimal]

    total: FieldMetadata[Decimal]

    @model_validator(mode="after")
    def validate_invoice_total(self):

        subtotal = self.subtotal.value
        tax = self.tax.value
        total = self.total.value

        if subtotal is not None and tax is not None and total is not None:
            if subtotal + tax != total:
                raise ValueError(
                    "Invoice total must equal subtotal + tax"
                )

        return self

    @model_validator(mode="after")
    def validate_required_fields(self):

        required_fields = {
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "currency": self.currency,
            "subtotal": self.subtotal,
            "total": self.total,
        }

        for field_name, metadata in required_fields.items():
            if metadata.value is None:
                raise ValueError(
                    f"{field_name} is required for invoice processing"
                )

        return self

    @field_validator("currency")
    @classmethod
    def validate_currency(cls, metadata):

        if metadata.value is not None:

            currency_code = metadata.value.upper()

            currency = pycountry.currencies.get(
                alpha_3=currency_code
            )

            if currency is None:
                raise ValueError(
                    f"Invalid ISO 4217 currency code: {currency_code}"
                )

            metadata.value = currency_code

        return metadata

    
    @model_validator(mode="after")
    def validate_non_negative_amounts(self):

        amount_fields = {
            "subtotal": self.subtotal,
            "tax": self.tax,
            "total": self.total,
        }

        for field_name, metadata in amount_fields.items():

            if metadata.value is not None and metadata.value < 0:
                raise ValueError(
                    f"{field_name} cannot be negative"
                )

        return self

    
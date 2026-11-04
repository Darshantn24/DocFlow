
from pydantic import BaseModel, ConfigDict

from docflow.invoice import Invoice
from docflow.validation import (
    ValidationResult,
    validate_invoice,
)
from docflow.routing import (
    RoutingResult,
    route_document,
)


class ProcessingResult(BaseModel):

    model_config = ConfigDict(extra="forbid")

    document_type: str = "invoice"
    validation_results: list[ValidationResult]
    routing_result: RoutingResult


def process_invoice(
    invoice: Invoice,
    confidence: float | None = None
) -> ProcessingResult:

    # Step 1: Validate invoice
    validation_results = validate_invoice(invoice)

    # Step 2: Determine routing decision
    routing_result = route_document(
        results=validation_results,
        confidence=confidence
    )

    # Step 3: Return consolidated result
    return ProcessingResult(
        validation_results=validation_results,
        routing_result=routing_result
    )

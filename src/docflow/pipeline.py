
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict

from docflow.invoice import Invoice
from docflow.validation import ValidationResult, validate_invoice
from docflow.routing import RoutingResult, route_document
from docflow.ocr.document import load_document_image
from docflow.ocr.preprocessing import preprocess_image
from docflow.ocr.engine import OCRResult, extract_text
from docflow.extraction import (
    extract_invoice,
    needs_invoice_number_fallback,
)

class ProcessingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    document_type: str = "invoice"
    invoice: Invoice | None = None
    ocr_result: OCRResult | None = None
    validation_results: list[ValidationResult]
    routing_result: RoutingResult


def process_invoice(
    invoice: Invoice,
    confidence: float | None = None,
) -> ProcessingResult:

    validation_results = validate_invoice(invoice)

    routing_result = route_document(
        results=validation_results,
        confidence=confidence,
    )

    return ProcessingResult(
        invoice=invoice,
        validation_results=validation_results,
        routing_result=routing_result,
    )


def process_document(
    file_path: str | Path,
) -> ProcessingResult:
    """
    End-to-end processing of a single-page invoice image or PDF.

    OCR confidence is not treated as calibrated invoice confidence.
    Therefore, routing defaults to human review until a calibrated
    confidence model is implemented.
    """

    image = load_document_image(file_path)

    processed_image = preprocess_image(
        image,
        denoise=True,
        threshold=True,
    )

    ocr_result = extract_text(processed_image)

    fallback_ocr_result = None

    if needs_invoice_number_fallback(ocr_result):
        fallback_image = preprocess_image(
            image,
            denoise=True,
            threshold=False,
        )

        fallback_ocr_result = extract_text(
            fallback_image,
            config="--oem 3 --psm 11",
        )

    invoice = extract_invoice(
        ocr_result,
        fallback_ocr_result=fallback_ocr_result,
    )

    result = process_invoice(invoice, confidence=None)

    return ProcessingResult(
        invoice=invoice,
        ocr_result=ocr_result,
        validation_results=result.validation_results,
        routing_result=result.routing_result,
    )
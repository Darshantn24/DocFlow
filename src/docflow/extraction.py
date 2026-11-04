import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from docflow.enums import FieldStatus, Provenance
from docflow.invoice import Invoice
from docflow.models import FieldMetadata
from docflow.ocr.engine import OCRResult, OCRWord


# -------------------------------
# FIELD PATTERNS
# -------------------------------

INVOICE_NUMBER_PATTERN = re.compile(
    r"\b(?:invoice\s*(?:no\.?|number|#)|inv\s*#)"
    r"\s*[:#\-]?\s*([A-Z0-9][A-Z0-9/_\-]*)",
    re.IGNORECASE,
)

DATE_PATTERN = re.compile(
    r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b"
)

AMOUNT_PATTERN = re.compile(
    r"(?<![A-Z0-9])(?:₹|INR|USD|EUR|GBP)?\s*"
    r"(-?\d[\d,]*(?:\.\d{1,2})?)",
    re.IGNORECASE,
)

CURRENCY_CODES = {"INR", "USD", "EUR", "GBP"}


# -------------------------------
# OCR HELPERS
# -------------------------------

def _get_lines(ocr_result: OCRResult) -> list[list[OCRWord]]:
    """Group OCR words into their original text lines."""
    grouped = {}

    for word in ocr_result.words:
        key = (
            word.page_number,
            word.block_number,
            word.paragraph_number,
            word.line_number,
        )
        grouped.setdefault(key, []).append(word)

    return [
        sorted(words, key=lambda item: item.x)
        for words in grouped.values()
    ]


def _line_text(words: list[OCRWord]) -> str:
    return " ".join(word.text for word in words)


def _evidence(words: list[OCRWord]) -> tuple[str, str, float]:
    """Return evidence text, bounding-box location and confidence."""
    text = _line_text(words)

    x1 = min(word.x for word in words)
    y1 = min(word.y for word in words)
    x2 = max(word.x + word.width for word in words)
    y2 = max(word.y + word.height for word in words)

    confidence = sum(word.confidence for word in words) / len(words)

    location = (
        f"page={words[0].page_number}, "
        f"x={x1}, y={y1}, width={x2-x1}, height={y2-y1}"
    )

    return text, location, confidence


def _absent() -> FieldMetadata:
    return FieldMetadata(
        status=FieldStatus.ABSENT,
        provenance=Provenance.NONE,
    )


def _unreadable(
    raw_text: str,
    evidence_text: str,
    location: str,
    confidence: float,
    candidate=None,
) -> FieldMetadata:
    return FieldMetadata(
        value=None,
        candidate=candidate,
        raw_text=raw_text,
        evidence_text=evidence_text,
        source_location=location,
        confidence=confidence / 100,
        status=FieldStatus.UNREADABLE,
        provenance=Provenance.EXTRACTED,
    )


def _present(
    value,
    raw_text: str,
    evidence_text: str,
    location: str,
    confidence: float,
) -> FieldMetadata:
    return FieldMetadata(
        value=value,
        raw_text=raw_text,
        evidence_text=evidence_text,
        source_location=location,
        confidence=confidence / 100,
        status=FieldStatus.PRESENT,
        provenance=Provenance.EXTRACTED,
    )


# -------------------------------
# FIELD EXTRACTION
# -------------------------------

def _extract_invoice_number(lines):
    for words in lines:
        text, location, confidence = _evidence(words)
        match = INVOICE_NUMBER_PATTERN.search(text)

        if match:
            value = match.group(1).strip(":- ")

            if value:
                return _present(
                    value, value, text, location, confidence
                )

    return _absent()


def _parse_date(raw_date: str):
    formats = (
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%m/%d/%Y",
        "%m-%d-%Y",
    )

    valid_dates = set()

    for fmt in formats:
        try:
            valid_dates.add(datetime.strptime(raw_date, fmt).date())
        except ValueError:
            continue

    return valid_dates


def _extract_invoice_date(lines):
    for words in lines:
        text, location, confidence = _evidence(words)

        if not re.search(r"\b(invoice\s*)?date\b", text, re.IGNORECASE):
            continue

        match = DATE_PATTERN.search(text)

        if not match:
            return _unreadable(
                text, text, location, confidence
            )

        raw_date = match.group(1)
        valid_dates = _parse_date(raw_date)

        if len(valid_dates) == 1:
            value = valid_dates.pop()
            return _present(
                value, raw_date, text, location, confidence
            )

        return _unreadable(
            raw_date,
            text,
            location,
            confidence,
            candidate=None,
        )

    return _absent()


def _extract_currency(lines):
    for words in lines:
        text, location, confidence = _evidence(words)
        upper_text = text.upper()

        for code in CURRENCY_CODES:
            if re.search(rf"\b{code}\b", upper_text):
                return _present(
                    code, code, text, location, confidence
                )

        if "₹" in text:
            return _present(
                "INR", "₹", text, location, confidence
            )

        if "€" in text:
            return _present(
                "EUR", "€", text, location, confidence
            )

        if "£" in text:
            return _present(
                "GBP", "£", text, location, confidence
            )

        # A dollar sign alone is ambiguous.
        if "$" in text:
            return _unreadable(
                "$", text, location, confidence
            )

    return _absent()


def _extract_amount(lines, labels):
    for words in lines:
        text, location, confidence = _evidence(words)

        for label in labels:
            match = re.search(
                rf"\b{label}\b\s*[:\-]?\s*(.*)",
                text,
                re.IGNORECASE,
            )

            if not match:
                continue

            amount_match = AMOUNT_PATTERN.search(match.group(1))

            if not amount_match:
                return _unreadable(
                    match.group(1), text, location, confidence
                )

            raw_amount = amount_match.group(1).replace(",", "")

            try:
                value = Decimal(raw_amount)
            except InvalidOperation:
                return _unreadable(
                    raw_amount, text, location, confidence
                )

            return _present(
                value,
                raw_amount,
                text,
                location,
                confidence,
            )

    return _absent()


# -------------------------------
# MAIN EXTRACTION FUNCTION
# -------------------------------

def extract_invoice(ocr_result: OCRResult) -> Invoice:
    """
    Extract invoice fields from structured OCR output.

    This is a rule-based baseline. It does not perform
    business validation or automatically resolve ambiguity.
    """
    if not isinstance(ocr_result, OCRResult):
        raise TypeError("ocr_result must be an OCRResult")

    lines = _get_lines(ocr_result)

    return Invoice(
        invoice_number=_extract_invoice_number(lines),
        invoice_date=_extract_invoice_date(lines),
        currency=_extract_currency(lines),
        subtotal=_extract_amount(
            lines, ["subtotal", "sub total"]
        ),
        tax=_extract_amount(
            lines, ["tax", "gst", "vat"]
        ),
        total=_extract_amount(
            lines, ["grand total", "total", "amount payable"]
        ),
    )
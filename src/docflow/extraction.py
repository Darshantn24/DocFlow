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

def needs_invoice_number_fallback(
    ocr_result: OCRResult,
) -> bool:
    """Check whether the invoice number may have been split by OCR."""

    for words in _get_lines(ocr_result):
        text, _, _ = _evidence(words)

        # Only inspect the line containing the invoice-number label.
        if not re.search(
            r"\b(?:invoice\s*(?:no\.?|number|#)|inv\s*#)",
            text,
            re.IGNORECASE,
        ):
            continue

        match = INVOICE_NUMBER_PATTERN.search(text)

        if not match:
            continue

        candidate = match.group(1)
        # A very short final segment may indicate OCR truncation.
        if "/" in candidate:
            final_segment = candidate.rsplit("/", 1)[-1]

            if len(final_segment) <= 2:
                return True

        # Find the OCR word containing the extracted candidate.
        candidate_word = next(
            (
                word
                for word in words
                if candidate in word.text
            ),
            None,
        )

        if candidate_word is None:
            continue

        candidate_right = candidate_word.x + candidate_word.width
        candidate_center_y = candidate_word.y + candidate_word.height / 2

        # Look for another alphanumeric OCR word immediately to its right.
        for word in words:
            word_center_y = word.y + word.height / 2

            if (
                word.x >= candidate_right
                and abs(word_center_y - candidate_center_y) <= 20
                and re.search(r"[A-Z0-9]", word.text, re.IGNORECASE)
            ):
                return True

    return False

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

def _extract_spatial_tax_component(ocr_result, label):
    """
    Extract CGST/SGST using vertical alignment and horizontal position.

    Selects the rightmost amount before the 'Total' label
    on the same approximate row.
    """
    words = ocr_result.words

    label_words = [
        word for word in words
        if word.text.strip().upper() == label
    ]

    for label_word in label_words:
        label_y = label_word.y + label_word.height / 2
        tolerance = max(24, label_word.height * 1.5)

        total_words = [
            word for word in words
            if word.text.strip().lower() == "total"
            and abs(
                (word.y + word.height / 2) - label_y
            ) <= tolerance
            and word.x > label_word.x
        ]

        if not total_words:
            continue

        total_word = min(total_words, key=lambda word: word.x)

        candidates = []

        for word in words:
            word_y = word.y + word.height / 2

            if abs(word_y - label_y) > tolerance:
                continue

            if word.x <= label_word.x:
                continue

            if word.x >= total_word.x:
                continue

            match = AMOUNT_PATTERN.search(word.text)

            if not match:
                continue

            raw_amount = match.group(1).replace(",", "")

            try:
                value = Decimal(raw_amount)
            except InvalidOperation:
                continue

            candidates.append((word, value, raw_amount))

        if candidates:
            word, value, raw_amount = max(
                candidates,
                key=lambda item: item[0].x
            )

            return _present(
                value=value,
                raw_text=raw_amount,
                evidence_text=f"{label} {word.text}",
                location=(
                    f"page={word.page_number}, "
                    f"x={word.x}, y={word.y}, "
                    f"width={word.width}, height={word.height}"
                ),
                confidence=word.confidence,
            )

    return _absent()


def _extract_taxable_base(ocr_result, label):
    """
    Extract the taxable base appearing after CGST/SGST
    and before the tax-rate and tax-amount columns.
    """
    words = ocr_result.words

    label_words = [
        word for word in words
        if word.text.strip().upper() == label
    ]

    for label_word in label_words:
        label_y = label_word.y + label_word.height / 2
        tolerance = max(24, label_word.height * 1.5)

        candidates = []

        for word in words:
            word_y = word.y + word.height / 2

            if abs(word_y - label_y) > tolerance:
                continue

            if word.x <= label_word.x:
                continue

            match = AMOUNT_PATTERN.fullmatch(word.text.strip())

            if not match:
                continue

            raw_amount = match.group(1).replace(",", "")

            try:
                value = Decimal(raw_amount)
            except InvalidOperation:
                continue

            if value < 0:
                continue

            candidates.append((word, value, raw_amount))

        if candidates:
            word, value, raw_amount = min(
                candidates,
                key=lambda item: item[0].x
            )

            return _present(
                value=value,
                raw_text=raw_amount,
                evidence_text=f"{label} {word.text}",
                location=(
                    f"page={word.page_number}, "
                    f"x={word.x}, y={word.y}, "
                    f"width={word.width}, height={word.height}"
                ),
                confidence=min(
                    word.confidence,
                    label_word.confidence
                ),
            )

    return _absent()


def _extract_spatial_total(ocr_result):
    """
    Extract invoice total by matching the 'Total' label
    with an amount on the same approximate row.
    """
    words = ocr_result.words
    candidates = []

    total_labels = [
        word for word in words
        if word.text.strip().lower() == "total"
    ]

    for label_word in total_labels:
        label_y = label_word.y + label_word.height / 2
        tolerance = max(24, label_word.height * 1.5)

        for word in words:
            word_y = word.y + word.height / 2

            if abs(word_y - label_y) > tolerance:
                continue

            if word.x <= label_word.x:
                continue

            match = AMOUNT_PATTERN.fullmatch(word.text.strip())

            if not match:
                continue

            raw_amount = match.group(1).replace(",", "")

            try:
                value = Decimal(raw_amount)
            except InvalidOperation:
                continue

            if value < 0:
                continue

            candidates.append(
                (word, label_word, value, raw_amount)
            )

    if not candidates:
        return _absent()

    word, label_word, value, raw_amount = max(
        candidates,
        key=lambda item: item[0].confidence
    )

    confidence = min(
        word.confidence,
        label_word.confidence
    )

    return _present(
        value=value,
        raw_text=raw_amount,
        evidence_text=f"{label_word.text} {word.text}",
        location=(
            f"page={word.page_number}, "
            f"x={word.x}, y={word.y}, "
            f"width={word.width}, height={word.height}"
        ),
        confidence=confidence,
    )


def _derive_total_tax(cgst, sgst):
    """Derive total tax only when both components are extracted."""
    if cgst.value is None or sgst.value is None:
        return _absent()

    value = cgst.value + sgst.value

    return FieldMetadata(
        value=value,
        raw_text=f"{cgst.raw_text} + {sgst.raw_text}",
        evidence_text=(
            f"CGST: {cgst.evidence_text}; "
            f"SGST: {sgst.evidence_text}"
        ),
        source_location=(
            f"CGST: {cgst.source_location}; "
            f"SGST: {sgst.source_location}"
        ),
        confidence=min(cgst.confidence, sgst.confidence),
        status=FieldStatus.PRESENT,
        provenance=Provenance.INFERRED,
        inference_basis="Sum of independently extracted CGST and SGST.",
    )


# -------------------------------
# MAIN EXTRACTION FUNCTION
# -------------------------------

def extract_invoice(ocr_result: OCRResult,fallback_ocr_result: OCRResult | None = None,
                ) -> Invoice:
    if not isinstance(ocr_result, OCRResult):
        raise TypeError("ocr_result must be an OCRResult")

    lines = _get_lines(ocr_result)

    cgst = _extract_spatial_tax_component(ocr_result, "CGST")
    sgst = _extract_spatial_tax_component(ocr_result, "SGST")
    cgst_base = _extract_taxable_base(ocr_result, "CGST")
    sgst_base = _extract_taxable_base(ocr_result, "SGST")
    tax = _extract_amount(lines, ["tax", "gst", "vat"])
    if tax.value is None:
        tax = _derive_total_tax(cgst, sgst)

    spatial_total = _extract_spatial_total(ocr_result)

    total = (
        spatial_total
        if spatial_total.value is not None
         else _extract_amount(
            lines, ["grand total", "amount payable", "total"]
        )
    )

    subtotal = _absent()

    if (
        cgst_base.value is not None
        and sgst_base.value is not None
        and cgst_base.value == sgst_base.value
    ):
        subtotal = FieldMetadata(
        value=cgst_base.value,
        raw_text=cgst_base.raw_text,
        evidence_text=(
            f"CGST taxable base: {cgst_base.evidence_text}; "
            f"SGST taxable base: {sgst_base.evidence_text}"
        ),
        source_location=(
            f"CGST: {cgst_base.source_location}; "
            f"SGST: {sgst_base.source_location}"
        ),
        confidence=min(
            cgst_base.confidence,
            sgst_base.confidence
        ),
        status=FieldStatus.PRESENT,
        provenance=Provenance.INFERRED,
        inference_basis=(
            "CGST and SGST rows contain the same taxable base."
        ),
    )

    invoice_number = _extract_invoice_number(lines)

    if fallback_ocr_result is not None:
        fallback_lines = _get_lines(fallback_ocr_result)
        fallback_number = _extract_invoice_number(fallback_lines)

        if (
            fallback_number.value is not None
            and (
                invoice_number.value is None
                or fallback_number.confidence > invoice_number.confidence
            )
        ):
            invoice_number = fallback_number

    return Invoice(

        invoice_number=invoice_number,
        invoice_date=_extract_invoice_date(lines),
        currency=_extract_currency(lines),
        subtotal=(
            subtotal
            if subtotal.value is not None
            else _extract_amount(
                lines, ["subtotal", "sub total"]
            )
    ),
tax=tax,
total=total,
cgst=cgst,
sgst=sgst,
)
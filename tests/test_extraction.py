from docflow.ocr.engine import OCRResult, OCRWord
from docflow.extraction import extract_invoice
from docflow.enums import FieldStatus
from docflow.extraction import needs_invoice_number_fallback

def make_ocr(lines, confidence=95):
    words = []
    y = 20

    for line_number, line in enumerate(lines, start=1):
        x = 10

        for word_number, text in enumerate(line.split(), start=1):
            words.append(
                OCRWord(
                    text=text,
                    confidence=confidence,
                    x=x,
                    y=y,
                    width=len(text) * 10,
                    height=15,
                    page_number=1,
                    block_number=1,
                    paragraph_number=1,
                    line_number=line_number,
                    word_number=word_number,
                )
            )
            x += len(text) * 10 + 5

        y += 30

    return OCRResult(
        full_text="\n".join(lines),
        words=words,
        mean_confidence=confidence,
        page_number=1,
        image_width=800,
        image_height=1000,
    )


def test_extract_complete_invoice():
    ocr = make_ocr([
        "Invoice No: INV-2026-001",
        "Invoice Date: 2026-10-25",
        "Currency: INR",
        "Subtotal: 1000.00",
        "GST: 180.00",
        "Grand Total: 1180.00",
    ])

    invoice = extract_invoice(ocr)

    assert invoice.invoice_number.value == "INV-2026-001"
    assert invoice.invoice_date.value.isoformat() == "2026-10-25"
    assert invoice.currency.value == "INR"
    assert invoice.subtotal.value == 1000
    assert invoice.tax.value == 180
    assert invoice.total.value == 1180


def test_missing_fields_remain_absent():
    invoice = extract_invoice(make_ocr(["Thank you for your purchase"]))

    assert invoice.invoice_number.status == FieldStatus.ABSENT
    assert invoice.total.status == FieldStatus.ABSENT


def test_ambiguous_date_is_not_accepted():
    invoice = extract_invoice(
        make_ocr(["Invoice Date: 05/11/2026"])
    )

    assert invoice.invoice_date.value is None
    assert invoice.invoice_date.status == FieldStatus.UNREADABLE


def test_unambiguous_date_is_extracted():
    invoice = extract_invoice(
        make_ocr(["Invoice Date: 25/11/2026"])
    )

    assert invoice.invoice_date.value.isoformat() == "2026-11-25"


def test_dollar_symbol_is_not_assumed_to_be_usd():
    invoice = extract_invoice(
        make_ocr(["Total: $150.00"])
    )

    assert invoice.currency.value is None
    assert invoice.currency.status == FieldStatus.UNREADABLE


def test_evidence_is_preserved():
    invoice = extract_invoice(
        make_ocr(["Grand Total: 1180.00"])
    )

    assert invoice.total.evidence_text == "Grand Total: 1180.00"
    assert invoice.total.source_location is not None
    assert invoice.total.confidence == 0.95


def test_comma_separated_amount():
    invoice = extract_invoice(
        make_ocr(["Grand Total: 12,500.00"])
    )

    assert invoice.total.value == 12500


def test_invalid_input_is_rejected():
    import pytest

    with pytest.raises(TypeError):
        extract_invoice("not OCR data")

def test_extract_realistic_invoice_number():
    ocr = make_ocr([
        "Invoice No.: KPH/26-27/1708"
    ])

    invoice = extract_invoice(ocr)

    assert invoice.invoice_number.value == "KPH/26-27/1708"


def test_fallback_ocr_recovers_complete_invoice_number():
    primary_ocr = make_ocr(
        ["Invoice No: KPH/2"],
        confidence=80,
    )

    fallback_ocr = make_ocr(
        ["Invoice No: KPH/26-27/1708"],
        confidence=95,
    )

    invoice = extract_invoice(
        primary_ocr,
        fallback_ocr_result=fallback_ocr,
    )

    assert invoice.invoice_number.value == "KPH/26-27/1708"

def test_fallback_detector_identifies_truncated_invoice_number():
    ocr = make_ocr(["Invoice No: KPH/2"])

    assert needs_invoice_number_fallback(ocr) is True


def test_fallback_detector_ignores_complete_invoice_number():
    ocr = make_ocr(["Invoice No: KPH/26-27/1708"])

    assert needs_invoice_number_fallback(ocr) is False
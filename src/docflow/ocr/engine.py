from pydantic import BaseModel, ConfigDict, Field
import numpy as np
import pytesseract
from pytesseract import Output


class OCRWord(BaseModel):
    """One recognized word and its location on the document."""

    model_config = ConfigDict(extra="forbid")

    text: str
    confidence: float = Field(ge=0.0, le=100.0)

    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(ge=0)
    height: int = Field(ge=0)

    page_number: int = Field(ge=1)
    block_number: int
    paragraph_number: int
    line_number: int
    word_number: int


class OCRResult(BaseModel):
    """Structured OCR output for one document page."""

    model_config = ConfigDict(extra="forbid")

    full_text: str
    words: list[OCRWord]

    mean_confidence: float | None = Field(
        default=None,
        ge=0.0,
        le=100.0,
    )

    page_number: int = Field(ge=1)
    image_width: int = Field(gt=0)
    image_height: int = Field(gt=0)


def extract_text(
    image: np.ndarray,
    *,
    page_number: int = 1,
    language: str = "eng",
    config: str = "--oem 3 --psm 6",
) -> OCRResult:
    """
    Extract text and word-level metadata using Tesseract.

    Args:
        image: Grayscale, BGR or RGB image as a NumPy array.
        page_number: One-based page number.
        language: Tesseract language code.
        config: Tesseract OCR configuration.

    Returns:
        OCRResult containing recognized words, confidence and locations.
    """
    if not isinstance(image, np.ndarray):
        raise TypeError("image must be a NumPy array")

    if image.size == 0:
        raise ValueError("image cannot be empty")

    if image.ndim not in (2, 3):
        raise ValueError("Expected a grayscale or color image")

    if page_number < 1:
        raise ValueError("page_number must be at least 1")

    data = pytesseract.image_to_data(
        image,
        lang=language,
        config=config,
        output_type=Output.DICT,
    )

    words = []

    for index, raw_text in enumerate(data["text"]):
        text = str(raw_text).strip()

        if not text:
            continue

        try:
            confidence = float(data["conf"][index])
        except (ValueError, TypeError):
            continue

        # Tesseract uses -1 for non-word entries.
        if confidence < 0:
            continue

        words.append(
            OCRWord(
                text=text,
                confidence=confidence,
                x=int(data["left"][index]),
                y=int(data["top"][index]),
                width=int(data["width"][index]),
                height=int(data["height"][index]),
                page_number=page_number,
                block_number=int(data["block_num"][index]),
                paragraph_number=int(data["par_num"][index]),
                line_number=int(data["line_num"][index]),
                word_number=int(data["word_num"][index]),
            )
        )

    full_text = " ".join(word.text for word in words)

    mean_confidence = (
        sum(word.confidence for word in words) / len(words)
        if words
        else None
    )

    height, width = image.shape[:2]

    return OCRResult(
        full_text=full_text,
        words=words,
        mean_confidence=mean_confidence,
        page_number=page_number,
        image_width=width,
        image_height=height,
    )
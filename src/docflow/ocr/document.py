from pathlib import Path

import cv2
import numpy as np
import pymupdf

from docflow.ocr.preprocessing import load_image


SUPPORTED_IMAGES = {".png", ".jpg", ".jpeg", ".tiff", ".bmp"}


def load_document_image(file_path: str | Path) -> np.ndarray:
    """
    Load an image or a single-page PDF as an OpenCV BGR image.

    Multi-page PDFs are deliberately rejected in v1.
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    extension = path.suffix.lower()

    if extension in SUPPORTED_IMAGES:
        return load_image(path)

    if extension == ".pdf":
        with pymupdf.open(path) as pdf:
            if len(pdf) != 1:
                raise ValueError(
                    "DocFlow v1 supports single-page PDFs only."
                )

            page = pdf[0]
            pixmap = page.get_pixmap(dpi=200, alpha=False)

            rgb = np.frombuffer(
                pixmap.samples, dtype=np.uint8
            ).reshape(pixmap.height, pixmap.width, 3)

            return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    raise ValueError(f"Unsupported document format: {extension}")
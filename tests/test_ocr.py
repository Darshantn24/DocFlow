import numpy as np
import pytest

from docflow.ocr.preprocessing import load_image, preprocess_image
from docflow.ocr.engine import extract_text


def test_preprocess_color_image():
    image = np.zeros((100, 200, 3), dtype=np.uint8)

    result = preprocess_image(image)

    assert result.shape == (100, 200)
    assert result.dtype == np.uint8


def test_preprocess_grayscale_image():
    image = np.zeros((100, 200), dtype=np.uint8)

    result = preprocess_image(image)

    assert result.shape == (100, 200)


def test_preprocess_rejects_empty_image():
    image = np.array([], dtype=np.uint8)

    with pytest.raises(ValueError):
        preprocess_image(image)


def test_preprocess_rejects_invalid_input():
    with pytest.raises(TypeError):
        preprocess_image("not-an-image")


def test_load_image_rejects_missing_file(tmp_path):
    missing_file = tmp_path / "missing.png"

    with pytest.raises(FileNotFoundError):
        load_image(missing_file)


def test_extract_text_returns_structured_result(monkeypatch):
    import docflow.ocr.engine as engine

    fake_data = {
        "text": ["Invoice", "12345", ""],
        "conf": ["95.0", "90.0", "-1"],
        "left": [10, 100, 0],
        "top": [20, 20, 0],
        "width": [60, 50, 0],
        "height": [15, 15, 0],
        "block_num": [1, 1, 0],
        "par_num": [1, 1, 0],
        "line_num": [1, 1, 0],
        "word_num": [1, 2, 0],
    }

    def fake_image_to_data(*args, **kwargs):
        return fake_data

    monkeypatch.setattr(
        engine.pytesseract,
        "image_to_data",
        fake_image_to_data,
    )

    image = np.zeros((200, 300), dtype=np.uint8)

    result = extract_text(image, page_number=1)

    assert result.full_text == "Invoice 12345"
    assert len(result.words) == 2
    assert result.words[0].text == "Invoice"
    assert result.words[0].confidence == 95.0
    assert result.words[0].x == 10
    assert result.words[1].text == "12345"
    assert result.mean_confidence == 92.5
    assert result.image_width == 300
    assert result.image_height == 200
    assert result.page_number == 1


def test_extract_text_rejects_invalid_page_number():
    image = np.zeros((100, 100), dtype=np.uint8)

    with pytest.raises(ValueError):
        extract_text(image, page_number=0)


def test_extract_text_handles_no_recognized_words(monkeypatch):
    import docflow.ocr.engine as engine

    fake_data = {
        "text": ["", " "],
        "conf": ["-1", "-1"],
        "left": [0, 0],
        "top": [0, 0],
        "width": [0, 0],
        "height": [0, 0],
        "block_num": [0, 0],
        "par_num": [0, 0],
        "line_num": [0, 0],
        "word_num": [0, 0],
    }

    monkeypatch.setattr(
        engine.pytesseract,
        "image_to_data",
        lambda *args, **kwargs: fake_data,
    )

    image = np.zeros((100, 100), dtype=np.uint8)

    result = extract_text(image)

    assert result.full_text == ""
    assert result.words == []
    assert result.mean_confidence is None
"""Tesseract itself (D-09, app/integrations/ocr.py), on rendered receipt and UPI images.

The images are drawn here with a real font, cleaned like an upload, read by the installed
Tesseract and parsed: the whole server path except the HTTP layer. Skipped when Tesseract
(TESSERACT_CMD) or a TrueType font is missing, so the suite still runs on any machine.
"""

import io
import shutil
from datetime import date
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.core.config import get_settings
from app.integrations.ocr import (
    MIN_OCR_WIDTH,
    OcrUnavailableError,
    TesseractOcrProvider,
    lines_from_tsv,
    prepare_for_ocr,
)
from app.services import receipt_parsing
from app.utils.images import clean_image
from tests.image_support import png_bytes

TODAY = date(2026, 12, 8)
FONTS = (
    Path("C:/Windows/Fonts/arial.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
)
FONT = next((font for font in FONTS if font.exists()), None)
TESSERACT = shutil.which(get_settings().tesseract_cmd)

needs_tesseract = pytest.mark.skipif(
    TESSERACT is None or FONT is None, reason="Tesseract (TESSERACT_CMD) or a font is missing"
)

RECEIPT = [
    "FRESH MART SUPERMARKET",
    "No. 12, Anna Salai, Chennai 600002",
    "GSTIN: 33AABCU9603R1ZM",
    "TAX INVOICE",
    "Bill No: FM/2026/04512   Date: 29/11/2026 18:42",
    "Milk 1L            2    60.00    120.00",
    "Basmati Rice 5kg   1   420.00   420.00",
    "Sub Total                         540.00",
    "CGST @2.5%                         12.86",
    "SGST @2.5%                         12.86",
    "Round Off                          0.28",
    "Grand Total                 Rs. 566.00",
    "Total Qty: 3",
    "Thank you! Visit again",
]
GPAY = [
    "Google Pay",
    "To FRESH MART",
    "fresh.mart@okaxis",
    "₹450",
    "Completed",
    "5 Dec 2026, 7:42 pm",
    "UPI transaction ID",
    "534912345678",
    "From: Asha (asha.k@okhdfcbank)",
]


def render(lines: list[str], *, size: int = 28, photo_like: bool = False) -> bytes:
    """Black text on white; `photo_like` tilts, blurs, fades and JPEG-compresses it."""
    assert FONT is not None
    font = ImageFont.truetype(str(FONT), size)
    step = int(size * 1.6)
    image = Image.new("RGB", (800, 60 + len(lines) * step), "white")
    draw = ImageDraw.Draw(image)
    for row, line in enumerate(lines):
        draw.text((30, 30 + row * step), line, fill="black", font=font)
    output = io.BytesIO()
    if photo_like:
        image = image.rotate(1.5, expand=True, fillcolor="white").filter(
            ImageFilter.GaussianBlur(0.8)
        )
        image = image.convert("L").point(lambda value: min(255, value + 25)).convert("RGB")
        image.save(output, "JPEG", quality=60)
    else:
        image.save(output, "PNG")
    return output.getvalue()


def read(image: bytes) -> str:
    assert TESSERACT is not None
    provider = TesseractOcrProvider(TESSERACT, "eng")
    result = provider.read_text(clean_image(image).data)
    assert result.provider == "tesseract"
    assert result.confidence is not None
    assert result.confidence > 0.8
    return receipt_parsing.mask_personal_details(result.text)


def test_tesseract_lines_are_rebuilt_from_its_tsv_output() -> None:
    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "1\t1\t0\t0\t0\t0\t0\t0\t800\t600\t-1\t\n"
        "5\t1\t1\t1\t1\t1\t10\t10\t50\t20\t96.5\tGrand\n"
        "5\t1\t1\t1\t1\t2\t70\t10\t50\t20\t93.5\tTotal\n"
        "5\t1\t1\t1\t2\t1\t10\t40\t50\t20\t90\t566.00\n"
    )

    text, confidence = lines_from_tsv(tsv)

    assert text == "Grand Total\n566.00"
    assert confidence == 0.933


def test_small_images_are_enlarged_and_made_gray_for_ocr() -> None:
    prepared = Image.open(io.BytesIO(prepare_for_ocr(png_bytes((300, 600)))))

    assert prepared.mode == "L"
    assert prepared.size == (MIN_OCR_WIDTH, 2400)


def test_a_missing_program_is_reported_not_crashed() -> None:
    provider = TesseractOcrProvider("no-such-tesseract-program", "eng")

    with pytest.raises(OcrUnavailableError):
        provider.read_text(png_bytes())


@pytest.mark.tesseract
@needs_tesseract
@pytest.mark.parametrize("photo_like", [False, True], ids=["clean", "photo-like"])
def test_a_rendered_receipt_is_read_correctly(photo_like: bool) -> None:
    fields = receipt_parsing.parse_receipt(read(render(RECEIPT, photo_like=photo_like)), TODAY)

    assert fields["merchant"] == "FRESH MART SUPERMARKET"
    assert fields["total"] == "566.00"
    assert fields["date"] == "2026-11-29"
    # A misread tax is dropped rather than guessed, so it is either right or missing.
    assert fields["tax"] in ("25.72", None)


@pytest.mark.tesseract
@needs_tesseract
@pytest.mark.parametrize("photo_like", [False, True], ids=["clean", "photo-like"])
def test_a_rendered_google_pay_screen_is_read_correctly(photo_like: bool) -> None:
    text = read(render(GPAY, size=34, photo_like=photo_like))
    fields = receipt_parsing.parse_upi_screenshot(text, TODAY)

    assert receipt_parsing.looks_like_upi_screenshot(text)
    assert "okaxis" not in text
    assert "okhdfcbank" not in text
    assert fields["payee_name"] == "FRESH MART"
    assert fields["amount"] == "450.00"
    assert fields["paid_at"] == "2026-12-05T19:42"
    assert fields["upi_reference"] == "534912345678"
    assert fields["payment_status"] == "success"

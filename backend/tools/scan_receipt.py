"""Try receipt scanning on your own images, without the app or the database (D-09, T-509).

    cd backend
    .venv\\Scripts\\python -m tools.scan_receipt var\\samples
    .venv\\Scripts\\python -m tools.scan_receipt photo1.jpg screenshot2.png

The same steps as the server: clean the image, read it with Tesseract (TESSERACT_CMD), mask
UPI IDs and phone numbers, then parse. Nothing is stored or sent anywhere. Only the masked
text and the suggested fields are printed.

Keep real receipts in `backend/var/samples/` (git-ignored): they are personal financial
data and must never be committed.
"""

import argparse
import io
import json
import sys
from datetime import date
from pathlib import Path

from app.core.config import get_settings
from app.integrations.ocr import OcrUnavailableError, TesseractOcrProvider
from app.services import receipt_parsing
from app.utils.images import ImageRejectedError, clean_image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def images_in(paths: list[Path]) -> list[Path]:
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found += sorted(p for p in path.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
        else:
            found.append(path)
    return found


def scan(path: Path, provider: TesseractOcrProvider, today: date, show_text: bool) -> None:
    print(f"===== {path.name}")
    try:
        cleaned = clean_image(path.read_bytes())
        result = provider.read_text(cleaned.data)
    except (ImageRejectedError, OcrUnavailableError, OSError) as exc:
        print(f"could not read: {exc}")
        return
    text = receipt_parsing.mask_personal_details(result.text)
    is_upi = receipt_parsing.looks_like_upi_screenshot(text)
    fields = (
        receipt_parsing.parse_upi_screenshot(text, today)
        if is_upi
        else receipt_parsing.parse_receipt(text, today)
    )
    print(
        f"kind: {'upi_screenshot' if is_upi else 'receipt'}   OCR confidence: {result.confidence}"
    )
    if show_text:
        print("--- masked text")
        print(text)
    print("--- suggested fields")
    print(json.dumps(fields, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("paths", nargs="+", type=Path, help="image files or folders")
    parser.add_argument("--no-text", action="store_true", help="print only the fields")
    args = parser.parse_args()
    settings = get_settings()
    provider = TesseractOcrProvider(settings.tesseract_cmd, settings.tesseract_languages)
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")  # ₹ on a Windows console
    for path in images_in(args.paths):
        scan(path, provider, date.today(), show_text=not args.no_text)


if __name__ == "__main__":
    main()

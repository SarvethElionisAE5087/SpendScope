"""Reading text from receipt images (D-09: Tesseract on our own server, T-509).

`OcrProvider` is the interface the receipt service uses; `TesseractOcrProvider` runs the
Tesseract program. It is given a fresh grayscale PNG made from the already cleaned image,
never the uploaded bytes, and it runs without a shell, with a time limit.

Only the text comes back from here. Turning it into merchant, date and amounts is the
parsers' job (app/services/receipt_parsing.py), so another provider can be added later.
"""

import csv
import io
import shutil
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

from PIL import Image, ImageOps

from app.core.config import get_settings

TESSERACT_TIMEOUT_SECONDS = 60
# Small screenshots are enlarged: Tesseract reads best with text about 30 px tall.
MIN_OCR_WIDTH = 1200


class OcrUnavailableError(Exception):
    """The provider cannot run (not installed, switched off, timed out or crashed)."""


@dataclass(frozen=True)
class OcrResult:
    text: str
    # Mean word confidence, 0 to 1; None if the provider gives none.
    confidence: float | None
    provider: str


class OcrProvider(Protocol):
    name: str

    def read_text(self, image: bytes) -> OcrResult:
        """Text of the image, line by line. Raise OcrUnavailableError if it cannot run."""
        ...


class DisabledOcrProvider:
    name = "none"

    def read_text(self, image: bytes) -> OcrResult:
        raise OcrUnavailableError("Receipt scanning is switched off on this server.")


def prepare_for_ocr(image: bytes) -> bytes:
    """Grayscale, contrast stretched, small images enlarged; returned as PNG."""
    with Image.open(io.BytesIO(image)) as original:
        gray = ImageOps.autocontrast(ImageOps.grayscale(original))
    if gray.width < MIN_OCR_WIDTH:
        scale = MIN_OCR_WIDTH / gray.width
        gray = gray.resize((MIN_OCR_WIDTH, round(gray.height * scale)), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    gray.save(output, format="PNG")
    return output.getvalue()


def lines_from_tsv(tsv: str) -> tuple[str, float | None]:
    """Rebuild the text, one line per Tesseract line, and the mean word confidence."""
    lines: dict[tuple[str, str, str, str], list[str]] = {}
    confidences: list[float] = []
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        word = (row.get("text") or "").strip()
        if row.get("level") != "5" or not word:
            continue
        key = (row["page_num"], row["block_num"], row["par_num"], row["line_num"])
        lines.setdefault(key, []).append(word)
        confidence = float(row.get("conf") or -1)
        if confidence >= 0:
            confidences.append(confidence / 100)
    text = "\n".join(" ".join(words) for words in lines.values())
    mean = round(sum(confidences) / len(confidences), 3) if confidences else None
    return text, mean


class TesseractOcrProvider:
    def __init__(self, command: str, languages: str) -> None:
        self.command = command
        self.languages = languages
        self.name = "tesseract"

    def read_text(self, image: bytes) -> OcrResult:
        executable = shutil.which(self.command)
        if executable is None:
            raise OcrUnavailableError(f"Tesseract was not found ({self.command}).")
        # stdin/stdout instead of files; psm 4: a single column of text of varying sizes,
        # which suits receipts and payment screenshots.
        args = [executable, "stdin", "stdout", "-l", self.languages, "--psm", "4", "tsv"]
        try:
            completed = subprocess.run(  # noqa: S603  (fixed program and arguments, no shell)
                args,
                input=prepare_for_ocr(image),
                capture_output=True,
                timeout=TESSERACT_TIMEOUT_SECONDS,
                check=True,
            )
        except subprocess.TimeoutExpired as exc:
            raise OcrUnavailableError("Tesseract took too long.") from exc
        except (subprocess.CalledProcessError, OSError) as exc:
            raise OcrUnavailableError("Tesseract could not read the image.") from exc
        text, confidence = lines_from_tsv(completed.stdout.decode("utf-8", errors="replace"))
        return OcrResult(text=text, confidence=confidence, provider=self.name)


@lru_cache
def get_ocr_provider() -> OcrProvider:
    """The configured provider. Call it as `ocr.get_ocr_provider()`, so tests can replace it."""
    settings = get_settings()
    if settings.ocr_provider == "none":
        return DisabledOcrProvider()
    return TesseractOcrProvider(settings.tesseract_cmd, settings.tesseract_languages)

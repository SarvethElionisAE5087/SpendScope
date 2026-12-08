"""A stand-in for Tesseract, so tests decide what text an image "contains"."""

from app.integrations.ocr import OcrResult, OcrUnavailableError


class FakeOcrProvider:
    name = "fake"

    def __init__(self) -> None:
        self.text = ""
        self.unavailable = False
        self.calls = 0

    def read_text(self, image: bytes) -> OcrResult:
        self.calls += 1
        if self.unavailable:
            raise OcrUnavailableError("fake provider switched off")
        return OcrResult(text=self.text, confidence=0.9, provider=self.name)

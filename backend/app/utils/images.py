"""Checking and cleaning uploaded images (T-508, docs/SECURITY.md §7).

An upload is trusted only after Pillow has decoded it and written a fresh copy:
- the type comes from the file's first bytes (its "magic number"), never from its name or
  the Content-Type the client sent;
- the pixel count is checked before decoding, so a small file that would expand into a huge
  image (a "decompression bomb") is refused;
- the copy is turned upright by its EXIF orientation, then saved without any metadata: no
  EXIF (which can hold the GPS location where a photo was taken), no comments, no colour
  profile, and nothing hidden after the image data.
"""

import io
from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageOps

ImageContentType = Literal["image/jpeg", "image/png"]

MAX_IMAGE_BYTES = 10 * 1024 * 1024
# 40 megapixels: far more than a phone photo of a receipt needs.
MAX_IMAGE_PIXELS = 40_000_000
# Longer side of the stored copy. The app already sends about 2000 px; this bounds others.
MAX_STORED_SIDE = 3000
JPEG_QUALITY = 90

_SIGNATURES: tuple[tuple[bytes, ImageContentType, str], ...] = (
    (b"\xff\xd8\xff", "image/jpeg", "JPEG"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "PNG"),
)


class ImageRejectedError(ValueError):
    """The upload is not an image we accept. `code` is the API error code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class CleanImage:
    data: bytes
    content_type: ImageContentType
    width: int
    height: int

    @property
    def extension(self) -> str:
        return "jpg" if self.content_type == "image/jpeg" else "png"


def sniff_content_type(data: bytes) -> ImageContentType | None:
    for signature, content_type, _ in _SIGNATURES:
        if data.startswith(signature):
            return content_type
    return None


def clean_image(data: bytes) -> CleanImage:
    """Return a metadata-free copy of a JPEG or PNG image, or raise ImageRejectedError."""
    if len(data) > MAX_IMAGE_BYTES:
        raise ImageRejectedError("file_too_large", "The image is larger than 10 MB.")
    content_type = sniff_content_type(data)
    if content_type is None:
        raise ImageRejectedError("unsupported_file_type", "Only JPEG and PNG images are accepted.")
    expected_format = next(fmt for _, ctype, fmt in _SIGNATURES if ctype == content_type)
    try:
        with Image.open(io.BytesIO(data), formats=[expected_format]) as original:
            # Reading the size does not decode the pixels yet.
            width, height = original.size
            if width * height > MAX_IMAGE_PIXELS:
                raise ImageRejectedError(
                    "image_too_large", "The image has too many pixels (more than 40 megapixels)."
                )
            original.load()
            image = _upright_rgb(original)
    except ImageRejectedError:
        raise
    except Image.DecompressionBombError as exc:
        # Pillow's own, larger limit, checked when the file is opened.
        raise ImageRejectedError(
            "image_too_large", "The image has too many pixels (more than 40 megapixels)."
        ) from exc
    except (OSError, SyntaxError, ValueError) as exc:
        raise ImageRejectedError("invalid_image", "The file is not a readable image.") from exc

    if max(image.size) > MAX_STORED_SIDE:
        image.thumbnail((MAX_STORED_SIDE, MAX_STORED_SIDE), Image.Resampling.LANCZOS)
    # Nothing from the original file's metadata may be written back.
    image.info = {}
    output = io.BytesIO()
    if content_type == "image/jpeg":
        image.save(output, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    else:
        image.save(output, format="PNG", optimize=True)
    return CleanImage(output.getvalue(), content_type, image.width, image.height)


def _upright_rgb(image: Image.Image) -> Image.Image:
    """Apply the EXIF orientation, then convert to RGB (or keep grayscale).

    Transparent areas (common in screenshots) become white, which suits OCR.
    """
    upright = ImageOps.exif_transpose(image)
    if upright.mode == "L":
        return upright
    if upright.mode in ("RGBA", "LA") or (upright.mode == "P" and "transparency" in upright.info):
        rgba = upright.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return upright.convert("RGB")

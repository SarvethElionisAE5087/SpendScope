"""Checking and cleaning uploaded images (T-508, app/utils/images.py, SECURITY.md §7)."""

import io

import pytest
from PIL import Image

from app.utils.images import MAX_IMAGE_BYTES, ImageRejectedError, clean_image
from tests.image_support import jpeg_bytes, png_bytes, png_header_only


def open_clean(data: bytes) -> Image.Image:
    image = Image.open(io.BytesIO(data))
    image.load()
    return image


def test_a_photo_loses_its_gps_position_and_all_other_metadata() -> None:
    original = jpeg_bytes(gps=True, comment=b"taken at home")

    cleaned = clean_image(original)

    image = open_clean(cleaned.data)
    assert cleaned.content_type == "image/jpeg"
    assert image.format == "JPEG"
    assert dict(image.getexif()) == {}
    assert b"Exif" not in cleaned.data
    assert b"taken at home" not in cleaned.data
    assert "comment" not in image.info


def test_a_photo_taken_sideways_is_stored_upright() -> None:
    # EXIF orientation 6: the camera was turned; viewers rotate the 400 x 300 pixels 90°.
    cleaned = clean_image(jpeg_bytes((400, 300), orientation=6))

    assert (cleaned.width, cleaned.height) == (300, 400)


def test_a_screenshot_stays_a_png_without_text_chunks_or_transparency() -> None:
    cleaned = clean_image(png_bytes(transparent=True, text="upi://pay?pa=someone@bank"))

    image = open_clean(cleaned.data)
    assert cleaned.content_type == "image/png"
    assert cleaned.extension == "png"
    assert image.mode == "RGB"
    assert image.getpixel((0, 0)) == (255, 255, 255)
    assert b"someone@bank" not in cleaned.data


def test_anything_hidden_after_the_image_is_dropped() -> None:
    payload = b"<script>alert(1)</script>"

    cleaned = clean_image(jpeg_bytes() + payload)

    assert payload not in cleaned.data


def test_a_very_large_photo_is_scaled_down() -> None:
    cleaned = clean_image(jpeg_bytes((4500, 1500)))

    assert (cleaned.width, cleaned.height) == (3000, 1000)


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"MZ\x90\x00 a Windows program", "unsupported_file_type"),
        (b"GIF89a" + b"\x00" * 20, "unsupported_file_type"),
        (b"%PDF-1.7\n", "unsupported_file_type"),
        (b"", "unsupported_file_type"),
        (b"\xff\xd8\xff\xe0 broken JPEG", "invalid_image"),
        # A PNG that would decode to 2.5 billion pixels: refused before decoding.
        (png_header_only(50_000, 50_000), "image_too_large"),
        (b"\xff\xd8\xff" + b"\x00" * MAX_IMAGE_BYTES, "file_too_large"),
    ],
    ids=["exe", "gif", "pdf", "empty", "corrupt-jpeg", "pixel-bomb", "over-10-mb"],
)
def test_files_that_are_not_acceptable_images_are_refused(data: bytes, code: str) -> None:
    with pytest.raises(ImageRejectedError) as raised:
        clean_image(data)

    assert raised.value.code == code


def test_the_type_comes_from_the_content_not_a_claimed_name() -> None:
    # PNG bytes are stored as PNG whatever the upload claimed to be.
    assert clean_image(png_bytes()).content_type == "image/png"

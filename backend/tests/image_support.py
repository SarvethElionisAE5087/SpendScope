"""Small test images, made with Pillow, for the receipt tests."""

import io
import struct
import zlib

from PIL import ExifTags, Image, PngImagePlugin

# Bengaluru, as a photo's GPS position: exactly what must never be stored.
GPS = {ExifTags.GPS.GPSLatitudeRef: "N", ExifTags.GPS.GPSLatitude: (12.0, 58.0, 30.0)}


def jpeg_bytes(
    size: tuple[int, int] = (400, 300),
    *,
    color: str = "white",
    orientation: int | None = None,
    gps: bool = False,
    comment: bytes | None = None,
) -> bytes:
    exif = Image.Exif()
    exif[ExifTags.Base.Make] = "TestPhone"
    if orientation is not None:
        exif[ExifTags.Base.Orientation] = orientation
    if gps:
        exif[ExifTags.IFD.GPSInfo] = GPS
    output = io.BytesIO()
    extra = {"comment": comment} if comment else {}
    Image.new("RGB", size, color).save(output, "JPEG", exif=exif, **extra)
    return output.getvalue()


def png_bytes(
    size: tuple[int, int] = (300, 600), *, transparent: bool = False, text: str | None = None
) -> bytes:
    mode, color = ("RGBA", (0, 0, 0, 0)) if transparent else ("RGB", (30, 120, 200))
    info = PngImagePlugin.PngInfo()
    if text is not None:
        info.add_text("Comment", text)
    output = io.BytesIO()
    Image.new(mode, size, color).save(output, "PNG", pnginfo=info)
    return output.getvalue()


def png_header_only(width: int, height: int) -> bytes:
    """A PNG that claims to be `width` x `height` pixels but holds almost no data."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IEND", b"")

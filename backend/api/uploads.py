"""Validation helpers for uploaded files (kept in memory, never trusted by extension alone)."""
from werkzeug.datastructures import FileStorage

from api import ApiError

# Magic bytes at the start of the file.
IMAGE_SIGNATURES = {
    "png": (b"\x89PNG\r\n\x1a\n",),
    "jpg": (b"\xff\xd8\xff",),
}


def sniff_image(data: bytes) -> str | None:
    """Return 'png' / 'jpg' / 'webp' from the file header, or None."""
    for ext, sigs in IMAGE_SIGNATURES.items():
        if any(data.startswith(s) for s in sigs):
            return ext
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def read_image(file: FileStorage | None, field: str = "image") -> tuple[bytes, str]:
    """Read an uploaded image into memory; 400 if missing or not PNG/JPEG/WebP."""
    if file is None or not file.filename:
        raise ApiError("missing_file", f"Upload an image in the '{field}' field.", 400)
    data = file.read()
    if not data:
        raise ApiError("missing_file", "The uploaded file is empty.", 400)
    kind = sniff_image(data)
    if kind is None:
        raise ApiError("bad_image", "Only PNG, JPEG or WebP images are accepted.", 400)
    return data, kind

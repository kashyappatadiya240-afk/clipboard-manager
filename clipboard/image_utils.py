import hashlib
import io
import logging

from PIL import Image

logger = logging.getLogger(__name__)

MAX_IMAGE_BYTES = 20 * 1024 * 1024  # 20 MB safety limit
MAX_IMAGE_WIDTH = 4096              # Max supported pixel width (4K)
MAX_IMAGE_HEIGHT = 4096             # Max supported pixel height (4K)
MAX_TOTAL_PIXELS = 4096 * 4096      # 16.7 Megapixels ceiling to prevent RAM exhaustion
SAFE_IMAGE_FORMATS = ("PNG", "JPEG", "WEBP", "BMP", "GIF")

# Enforce Pillow global decompression bomb limit matching Klipora's ceiling
Image.MAX_IMAGE_PIXELS = MAX_TOTAL_PIXELS


def compute_image_pixel_hash(image_input: bytes | Image.Image) -> str | None:
    """Computes a deterministic SHA-256 hash based on uncompressed RGBA pixel data and dimensions.

    This ensures identical images produce the exact same hash regardless of PNG compression
    levels, chunk order, or encoding source (e.g. GDK texture vs GNOME screenshot on disk).
    """
    try:
        if isinstance(image_input, bytes):
            if len(image_input) > MAX_IMAGE_BYTES:
                return None
            with Image.open(io.BytesIO(image_input), formats=SAFE_IMAGE_FORMATS) as img:
                if img.width <= 0 or img.height <= 0 or img.width * img.height > MAX_TOTAL_PIXELS:
                    return None
                return _hash_pil_image(img)
        elif isinstance(image_input, Image.Image):
            if image_input.width <= 0 or image_input.height <= 0 or image_input.width * image_input.height > MAX_TOTAL_PIXELS:
                return None
            return _hash_pil_image(image_input)
    except Exception as e:
        logger.debug("Failed to compute image pixel hash: %s", e)
    return None


def _hash_pil_image(img: Image.Image) -> str:
    rgba = img.convert("RGBA")
    hasher = hashlib.sha256(f"{rgba.width}x{rgba.height}:".encode())
    hasher.update(rgba.tobytes())
    return hasher.hexdigest()


def process_image_data(
    raw_bytes: bytes,
) -> tuple[bytes, str, int, int] | None:
    """Validates, normalizes to lossless PNG, and returns (png_bytes, pixel_hash, width, height)."""
    if not raw_bytes or len(raw_bytes) > MAX_IMAGE_BYTES:
        return None

    try:
        with Image.open(io.BytesIO(raw_bytes), formats=SAFE_IMAGE_FORMATS) as img:
            width, height = img.size
            if width <= 0 or height <= 0:
                logger.warning("Image dimensions (%dx%d) are non-positive", width, height)
                return None
            if width > MAX_IMAGE_WIDTH or height > MAX_IMAGE_HEIGHT or (width * height) > MAX_TOTAL_PIXELS:
                logger.warning(
                    "Image dimensions (%dx%d, %d pixels) exceed limits (%dx%d, %d pixels)",
                    width,
                    height,
                    width * height,
                    MAX_IMAGE_WIDTH,
                    MAX_IMAGE_HEIGHT,
                    MAX_TOTAL_PIXELS,
                )
                return None

            pixel_hash = _hash_pil_image(img)

            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png_bytes = buf.getvalue()

            return png_bytes, pixel_hash, width, height
    except Exception as e:
        logger.debug("Image processing failed: %s", e)
        return None

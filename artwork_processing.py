"""PNG validation and non-destructive artwork export."""

import math
from pathlib import Path

from PIL import Image, ImageOps


DPI = 300
MAX_SIZE_CM = 20
LIBRARY_PIXELS = round(MAX_SIZE_CM * DPI / 2.54)


def pixels_for_size(size_cm: float) -> int:
    if not math.isfinite(size_cm) or not 0 < size_cm < MAX_SIZE_CM:
        raise ValueError("Size must be greater than 0 and less than 20 cm.")
    pixels = round(size_cm * DPI / 2.54)
    if pixels < 1:
        raise ValueError("Size is too small to produce even one pixel at 300 DPI.")
    return pixels


def save_resized(image: Image.Image, destination: Path, pixels: int) -> None:
    icc_profile = image.info.get("icc_profile")
    if image.mode == "P":
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    elif image.mode == "1":
        image = image.convert("L")
    resized = image.resize((pixels, pixels), Image.Resampling.LANCZOS)
    save_options = {"dpi": (DPI, DPI)}
    if icc_profile:
        save_options["icc_profile"] = icc_profile

    # Exclusive creation also protects the original if output is the library.
    with destination.open("xb") as output:
        try:
            resized.save(output, format="PNG", **save_options)
        except Exception:
            output.close()
            try:
                destination.unlink()
            except OSError as cleanup_error:
                raise OSError(
                    f"Image write failed and the incomplete output could not be removed: "
                    f"{cleanup_error}"
                ) from cleanup_error
            raise


def export_artwork(source: Path, destination: Path, pixels: int) -> None:
    """Resize a valid square PNG and create a new output file without overwriting."""
    with Image.open(source) as image:
        if image.format != "PNG":
            raise ValueError("File is not a PNG image.")
        dpi = image.info.get("dpi")
        if (
            not isinstance(dpi, (tuple, list))
            or len(dpi) != 2
            or not all(isinstance(value, (int, float)) and math.isfinite(value)
                       and abs(value - DPI) <= 0.1 for value in dpi)
        ):
            raise ValueError("Missing or invalid 300 DPI metadata.")
        image = ImageOps.exif_transpose(image)
        if image.width != image.height:
            raise ValueError("Artwork is not square.")
        if pixels > image.width:
            raise ValueError("Requested size would enlarge the artwork.")
        save_resized(image, destination, pixels)


def import_artwork(source: Path, destination: Path) -> None:
    """Add a square PNG as a standard library PNG."""
    with Image.open(source) as image:
        if image.format != "PNG":
            raise ValueError("File is not a PNG image.")
        image = ImageOps.exif_transpose(image)
        if image.width != image.height:
            raise ValueError("Artwork is not square.")
        save_resized(image, destination, LIBRARY_PIXELS)

"""Who, Me? The Cat Denies Everything.

Image entry for the make.fun bounty. The bundled picture shows a grey
tabby sitting on a keyboard, one paw on the keys, huge innocent eyes
denying everything while gibberish glows on the screen behind it.
This script validates the PNG gate (1024x1024, at most 1 MiB) and
copies the picture to the output path.
"""

import shutil
from pathlib import Path

SRC = Path(__file__).resolve().parent / "entry.png"
OUTPUT = Path("/output/entry.png")
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_SIZE = 1024
MAX_BYTES = 1048576  # 1 MiB gate limit
__all__ = ["SRC", "OUTPUT", "validate_png", "copy_entry", "main"]


def validate_png(data: bytes) -> None:
    """Check signature, IHDR dimensions and the byte-size gate."""
    if data[:8] != PNG_SIGNATURE:
        raise ValueError("entry.png is not a PNG file")
    width = int.from_bytes(data[16:20], "big")
    height = int.from_bytes(data[20:24], "big")
    if (width, height) != (EXPECTED_SIZE, EXPECTED_SIZE):
        raise ValueError(f"expected 1024x1024, got {width}x{height}")
    if len(data) > MAX_BYTES:
        raise ValueError(f"PNG is {len(data)} bytes, over the 1 MiB gate")


def copy_entry(source: Path = SRC, destination: Path = OUTPUT) -> Path:
    """Validate the bundled picture, copy it out, verify the copy."""
    validate_png(source.read_bytes())
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    if destination.stat().st_size != source.stat().st_size:
        raise OSError("copied PNG size differs from the source")
    return destination


def main() -> None:
    copy_entry()


if __name__ == "__main__":
    main()

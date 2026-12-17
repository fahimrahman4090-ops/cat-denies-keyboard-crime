"""Copy the bundled picture to the gate output path, checking its size."""

import shutil
from pathlib import Path

SRC = Path(__file__).resolve().parent / "entry.png"
OUTPUT = Path("/output/entry.png")


def main() -> None:
    data = SRC.read_bytes()
    # Gate: whole PNG, 1024x1024 (IHDR width/height), at most 1 MiB.
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert int.from_bytes(data[16:20], "big") == 1024
    assert int.from_bytes(data[20:24], "big") == 1024
    assert len(data) <= 1048576
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC, OUTPUT)


if __name__ == "__main__":
    main()

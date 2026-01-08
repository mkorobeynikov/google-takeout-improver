#!/usr/bin/env python3
"""Unpack all takeout archives into one folder."""

import re
import zipfile
from pathlib import Path


def get_archive_number(archive: Path) -> int:
    """Extract number from archive name (e.g., takeout-...-001.zip -> 1)."""
    match = re.search(r'-(\d+)\.zip$', archive.name)
    return int(match.group(1)) if match else 0


def unpack_takeout(directory: str = ".", output_dir: str = "takeout_unpacked") -> None:
    """Unpack all archives with 'takeout' prefix into one folder."""
    path = Path(directory)
    output = path / output_dir
    output.mkdir(exist_ok=True)

    archives = sorted(path.glob("takeout*.zip"), key=get_archive_number)

    if not archives:
        print("No takeout archives found")
        return

    print(f"Found {len(archives)} archives")

    for archive in archives:
        num = get_archive_number(archive)
        print(f"Unpacking [{num:03d}]: {archive.name}")
        with zipfile.ZipFile(archive, 'r') as zf:
            zf.extractall(output)

    print(f"\nDone! Extracted to: {output}")


if __name__ == "__main__":
    unpack_takeout()

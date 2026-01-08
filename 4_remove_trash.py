#!/usr/bin/env python3
"""Remove trash from the file."""

import os
from pathlib import Path


def remove_trash(directory: str = ".") -> None:
    """Remove json files and files starting with 'Screenshot' recursively."""
    path = Path(directory)

    removed_files = 0

    for file in path.rglob("*"):
        if not file.is_file():
            continue

        should_remove = (
            file.suffix.lower() == ".json" or
            file.name.startswith("Screenshot")
        )

        if should_remove:
            print(f"Removing file: {file}")
            file.unlink()
            removed_files += 1

    # Remove empty directories (bottom-up)
    removed_dirs = 0
    for dir in sorted(path.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if dir.is_dir() and not any(dir.iterdir()):
            print(f"Removing empty dir: {dir}")
            dir.rmdir()
            removed_dirs += 1

    print(f"\nTotal removed: {removed_files} files, {removed_dirs} directories")


if __name__ == "__main__":
    remove_trash()

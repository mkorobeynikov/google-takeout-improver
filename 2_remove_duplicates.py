#!/usr/bin/env python3
"""Remove duplicate files, preferring files in 'Фото YYYY' directories."""

import hashlib
import re
from collections import defaultdict
from pathlib import Path


def get_file_hash(file_path: Path) -> str:
    """Calculate MD5 hash of a file."""
    hasher = hashlib.md5()
    with open(file_path, 'rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def is_photo_year_dir(file_path: Path) -> bool:
    """Check if file is in a 'Фото YYYY' directory."""
    for parent in file_path.parents:
        if re.match(r'^Фото \d{4}$', parent.name):
            return True
    return False


def choose_file_to_keep(files: list[Path]) -> Path:
    """Choose which file to keep. Prefer files in 'Фото YYYY' directories."""
    for f in files:
        if is_photo_year_dir(f):
            return f
    return files[0]


def remove_duplicates(directory: str = "takeout_unpacked") -> None:
    """Find and remove duplicate files recursively."""
    path = Path(directory)

    if not path.exists():
        print(f"Directory not found: {directory}")
        return

    # Group files by hash
    hash_to_files: dict[str, list[Path]] = defaultdict(list)

    print("Scanning files...")
    files = [f for f in path.rglob("*") if f.is_file()]
    total = len(files)

    for i, file in enumerate(files, 1):
        if i % 100 == 0:
            print(f"Hashing: {i}/{total}")
        file_hash = get_file_hash(file)
        hash_to_files[file_hash].append(file)

    # Remove duplicates
    removed_count = 0
    for file_hash, files in hash_to_files.items():
        if len(files) > 1:
            keep = choose_file_to_keep(files)
            for f in files:
                if f != keep:
                    print(f"Removing duplicate: {f}")
                    f.unlink()
                    removed_count += 1

    print(f"\nTotal removed: {removed_count} duplicates")


if __name__ == "__main__":
    remove_duplicates()

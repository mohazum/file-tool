import hashlib
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .core import DEFAULT_CHUNK_SIZE, PART_PATTERN, PartInfo


def calculate_checksum(file_path: Path, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            sha256.update(chunk)
    return sha256.hexdigest()


def validate_parts(
    parts: List[PartInfo],
    verify_checksums: bool = False,
) -> Tuple[bool, List[str]]:
    errors = []

    if not parts:
        errors.append("No parts to validate")
        return False, errors

    # Check sequence continuity
    part_numbers = [p.part_number for p in parts]
    expected = list(range(1, parts[0].total_parts + 1))

    missing = set(expected) - set(part_numbers)
    if missing:
        errors.append(f"Missing parts: {sorted(missing)}")

    # Check for duplicates
    if len(part_numbers) != len(set(part_numbers)):
        errors.append("Duplicate part numbers detected")

    # Check total parts consistency
    total_parts = parts[0].total_parts
    for part in parts[1:]:
        if part.total_parts != total_parts:
            errors.append(f"Inconsistent total parts: {part.path.name}")

    # Verify checksums if requested
    if verify_checksums:
        for part in parts:
            if part.checksum is None:
                try:
                    part.checksum = calculate_checksum(part.path)
                except Exception as e:
                    errors.append(f"Cannot calculate checksum for {part.path.name}: {e}")

    is_valid = len(errors) == 0
    return is_valid, errors


def scan_directory_for_parts(directory: Path) -> Dict[str, List[PartInfo]]:
    directory = Path(directory)
    groups: Dict[str, List[PartInfo]] = {}

    if not directory.is_dir():
        return groups

    for file_path in directory.iterdir():
        if not file_path.is_file():
            continue

        match = PART_PATTERN.match(file_path.name)
        if not match:
            continue

        filename = match.group(1)
        part_num = int(match.group(2))
        total_parts = int(match.group(3))

        if filename not in groups:
            groups[filename] = []

        groups[filename].append(PartInfo(
            path=file_path,
            original_filename=filename,
            part_number=part_num,
            total_parts=total_parts,
            size=file_path.stat().st_size,
        ))

    # Sort each group by part number
    for filename in groups:
        groups[filename].sort()

    return groups


def find_incomplete_sets(directory: Path) -> List[Tuple[str, List[int], int]]:
    groups = scan_directory_for_parts(directory)
    incomplete = []

    for filename, parts in groups.items():
        if not parts:
            continue

        total_parts = parts[0].total_parts
        existing = {p.part_number for p in parts}
        missing = [i for i in range(1, total_parts + 1) if i not in existing]

        if missing:
            incomplete.append((filename, missing, total_parts))

    return incomplete


def format_size(size_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.2f} PB"


def get_safe_output_path(base_path: Path, filename: str) -> Path:
    base_path = Path(base_path)
    path = base_path / filename

    if not path.exists():
        return path

    # Add suffix to avoid overwriting
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1

    while True:
        new_filename = f"{stem}_{counter}{suffix}"
        new_path = base_path / new_filename
        if not new_path.exists():
            return new_path
        counter += 1


def parse_part_filename(filename: str) -> Optional[Tuple[str, int, int]]:
    match = PART_PATTERN.match(filename)
    if not match:
        return None

    return (
        match.group(1),
        int(match.group(2)),
        int(match.group(3)),
    )


def estimate_split_parts(file_size: int, chunk_size: int = DEFAULT_CHUNK_SIZE) -> int:
    if file_size == 0:
        return 1
    return (file_size + chunk_size - 1) // chunk_size

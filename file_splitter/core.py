import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple


DEFAULT_CHUNK_SIZE = 8 * 1024 * 1024

PART_PATTERN = re.compile(
    r"^(.+?)-p(\d{4})of(\d{4})$"
)


class SplitError(Exception):
    pass


class RebuildError(Exception):
    pass


@dataclass
class PartInfo:
    path: Path
    original_filename: str
    part_number: int
    total_parts: int
    checksum: Optional[str] = None
    size: int = 0

    def __lt__(self, other):
        return self.part_number < other.part_number


class FileSplitter:

    def __init__(
        self,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        progress_callback: Optional[Callable[[int, int], None]] = None,
        status_callback: Optional[Callable[[str], None]] = None,
    ):
        self.chunk_size = chunk_size
        self.progress_callback = progress_callback
        self.status_callback = status_callback
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def reset(self):
        self._cancelled = False

    def _report_progress(self, current: int, total: int):
        if self.progress_callback and not self._cancelled:
            self.progress_callback(current, total)

    def _report_status(self, message: str):
        if self.status_callback and not self._cancelled:
            self.status_callback(message)

    def split_file(
        self,
        input_path: Path,
        output_dir: Path,
    ) -> List[Path]:
        self.reset()
        input_path = Path(input_path)
        output_dir = Path(output_dir)

        if not input_path.exists():
            raise SplitError(f"Input file does not exist: {input_path}")
        if not input_path.is_file():
            raise SplitError(f"Input path is not a file: {input_path}")

        output_dir.mkdir(parents=True, exist_ok=True)

        file_size = input_path.stat().st_size
        if file_size == 0:
            total_parts = 1
        else:
            total_parts = (file_size + self.chunk_size - 1) // self.chunk_size

        self._report_status(f"Splitting {input_path.name} ({self._format_size(file_size)}) into {total_parts} parts...")

        base_name = input_path.stem
        extension = input_path.suffix

        if extension:
            part_base = f"{base_name}{extension}"
        else:
            part_base = base_name

        created_parts = []

        try:
            with open(input_path, "rb") as infile:
                bytes_written = 0

                for part_num in range(1, total_parts + 1):
                    if self._cancelled:
                        raise SplitError("Operation cancelled by user")

                    part_filename = f"{part_base}-p{part_num:04d}of{total_parts:04d}"
                    part_path = output_dir / part_filename

                    if part_path.exists():
                        raise SplitError(f"Part file already exists: {part_path}")

                    chunk_data = infile.read(self.chunk_size)

                    if file_size == 0 and part_num == 1:
                        chunk_data = b""

                    if chunk_data is None or (not chunk_data and file_size > 0):
                        break

                    with open(part_path, "wb") as outfile:
                        outfile.write(chunk_data)

                    created_parts.append(part_path)
                    bytes_written += len(chunk_data)

                    self._report_progress(bytes_written, file_size)

            self._report_status(f"Successfully created {len(created_parts)} part files")
            return created_parts

        except Exception as e:
            for part_path in created_parts:
                try:
                    part_path.unlink()
                except OSError:
                    pass
            if not isinstance(e, SplitError):
                raise SplitError(f"Error splitting file: {e}") from e
            raise

    def find_parts(
        self,
        search_path: Path,
        expected_original_filename: Optional[str] = None,
    ) -> Tuple[str, List[PartInfo]]:
        search_path = Path(search_path)

        potential_parts: List[Path] = []

        if search_path.is_file():
            potential_parts.append(search_path)
            search_dir = search_path.parent
        elif search_path.is_dir():
            potential_parts = list(search_path.glob("*-p????of????"))
            search_dir = search_path
        else:
            raise RebuildError(f"Invalid search path: {search_path}")

        if not potential_parts:
            raise RebuildError("No part files found")

        parts_dict: dict[str, PartInfo] = {}
        original_filename: Optional[str] = None
        expected_total: Optional[int] = None

        for part_path in potential_parts:
            match = PART_PATTERN.match(part_path.name)
            if not match:
                continue

            filename = match.group(1)
            part_num = int(match.group(2))
            total_parts = int(match.group(3))

            if original_filename is None:
                original_filename = filename
            elif filename != original_filename:
                raise RebuildError(
                    f"Inconsistent filenames found: '{original_filename}' vs '{filename}'"
                )

            if expected_total is None:
                expected_total = total_parts
            elif total_parts != expected_total:
                raise RebuildError(
                    f"Inconsistent part counts: expected {expected_total}, found {total_parts}"
                )

            key = f"{part_num:04d}"
            if key in parts_dict:
                raise RebuildError(
                    f"Duplicate part found: part {part_num} exists in both "
                    f"'{parts_dict[key].path.name}' and '{part_path.name}'"
                )

            try:
                size = part_path.stat().st_size
            except OSError as e:
                raise RebuildError(f"Cannot read part file {part_path.name}: {e}") from e

            parts_dict[key] = PartInfo(
                path=part_path,
                original_filename=filename,
                part_number=part_num,
                total_parts=total_parts,
                size=size,
            )

        if not parts_dict:
            raise RebuildError("No valid part files found (pattern: <name>-p####of####)")

        if original_filename is None:
            raise RebuildError("Could not determine original filename")

        if expected_total is None:
            raise RebuildError("Could not determine total part count")

        missing_parts = []
        for i in range(1, expected_total + 1):
            key = f"{i:04d}"
            if key not in parts_dict:
                missing_parts.append(i)

        if missing_parts:
            if len(missing_parts) <= 5:
                missing_str = ", ".join(str(p) for p in missing_parts)
            else:
                missing_str = f"{missing_parts[0]}-{missing_parts[-1]} ({len(missing_parts)} parts)"
            raise RebuildError(f"Missing parts: {missing_str}")

        sorted_parts = sorted(parts_dict.values())

        return original_filename, sorted_parts

    def rebuild_file(
        self,
        search_path: Path,
        output_dir: Optional[Path] = None,
        output_filename: Optional[str] = None,
        verify_checksums: bool = True,
    ) -> Path:
        self.reset()

        original_filename, parts = self.find_parts(search_path)

        if not parts:
            raise RebuildError("No parts to rebuild")

        if output_dir is None:
            output_dir = parts[0].path.parent
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(parents=True, exist_ok=True)

        if output_filename is None:
            output_filename = original_filename

        output_path = output_dir / output_filename

        if output_path.exists():
            raise RebuildError(f"Output file already exists: {output_path}")

        total_size = sum(p.size for p in parts)
        self._report_status(f"Rebuilding {output_filename} from {len(parts)} parts ({self._format_size(total_size)})...")

        rebuilt_size = 0

        try:
            with open(output_path, "wb") as outfile:
                for i, part in enumerate(parts, 1):
                    if self._cancelled:
                        outfile.close()
                        output_path.unlink()
                        raise RebuildError("Operation cancelled by user")

                    self._report_status(f"Processing part {i}/{len(parts)}: {part.path.name}")

                    if verify_checksums:
                        checksum = self._calculate_file_checksum(part.path)
                        part.checksum = checksum

                    with open(part.path, "rb") as infile:
                        while True:
                            chunk = infile.read(self.chunk_size)
                            if not chunk:
                                break
                            outfile.write(chunk)
                            rebuilt_size += len(chunk)
                            self._report_progress(rebuilt_size, total_size)

            self._report_status(f"Successfully rebuilt {output_filename}")
            return output_path

        except RebuildError:
            raise
        except Exception as e:
            try:
                output_path.unlink()
            except OSError:
                pass
            raise RebuildError(f"Error rebuilding file: {e}") from e

    def verify_rebuilt_file(
        self,
        rebuilt_path: Path,
        expected_checksum: Optional[str] = None,
    ) -> bool:
        rebuilt_path = Path(rebuilt_path)

        if not rebuilt_path.exists():
            raise RebuildError(f"Rebuilt file does not exist: {rebuilt_path}")

        actual_checksum = self._calculate_file_checksum(rebuilt_path)

        if expected_checksum and actual_checksum != expected_checksum:
            raise RebuildError(
                f"Checksum mismatch: expected {expected_checksum}, got {actual_checksum}"
            )

        return True

    def _calculate_file_checksum(self, file_path: Path) -> str:
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(self.chunk_size)
                if not chunk:
                    break
                sha256.update(chunk)
        return sha256.hexdigest()

    def _format_size(self, size_bytes: int) -> str:
        for unit in ["B", "KB", "MB", "GB", "TB"]:
            if size_bytes < 1024:
                return f"{size_bytes:.2f} {unit}"
            size_bytes /= 1024
        return f"{size_bytes:.2f} PB"

    def get_chunk_options(self) -> List[Tuple[str, int]]:
        return [
            ("1 MB", 1 * 1024 * 1024),
            ("2 MB", 2 * 1024 * 1024),
            ("4 MB", 4 * 1024 * 1024),
            ("8 MB (Default)", 8 * 1024 * 1024),
            ("16 MB", 16 * 1024 * 1024),
            ("32 MB", 32 * 1024 * 1024),
            ("64 MB", 64 * 1024 * 1024),
        ]

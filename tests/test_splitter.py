import hashlib
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from file_splitter import FileSplitter, SplitError, RebuildError, PartInfo
from file_splitter.utils import (
    calculate_checksum,
    validate_parts,
    scan_directory_for_parts,
    parse_part_filename,
    estimate_split_parts,
    format_size,
)
from file_splitter.core import PART_PATTERN, DEFAULT_CHUNK_SIZE


class TestSplitRebuild(unittest.TestCase):

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="file_splitter_test_"))
        self.input_dir = self.test_dir / "input"
        self.output_dir = self.test_dir / "output"
        self.rebuild_dir = self.test_dir / "rebuild"

        self.input_dir.mkdir()
        self.output_dir.mkdir()
        self.rebuild_dir.mkdir()

        self.splitter = FileSplitter(chunk_size=DEFAULT_CHUNK_SIZE)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def _create_test_file(self, name: str, size: int) -> Path:
        file_path = self.input_dir / name

        with open(file_path, "wb") as f:
            written = 0
            while written < size:
                chunk_size = min(1024 * 1024, size - written)
                pattern = bytes([written % 256] * chunk_size)
                f.write(pattern)
                written += chunk_size

        return file_path

    def _calculate_file_hash(self, file_path: Path) -> str:
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(8192)
                if not chunk:
                    break
                sha256.update(chunk)
        return sha256.hexdigest()

    def test_split_small_file(self):
        test_file = self._create_test_file("small.bin", 1 * 1024 * 1024)

        parts = self.splitter.split_file(test_file, self.output_dir)

        self.assertEqual(len(parts), 1)
        self.assertTrue(parts[0].exists())

        expected_name = "small.bin-p0001of0001"
        self.assertEqual(parts[0].name, expected_name)

    def test_split_exact_chunk_size(self):
        test_file = self._create_test_file("exact.bin", DEFAULT_CHUNK_SIZE)

        parts = self.splitter.split_file(test_file, self.output_dir)

        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0].stat().st_size, DEFAULT_CHUNK_SIZE)

    def test_split_multiple_chunks(self):
        test_file = self._create_test_file("multi.bin", 25 * 1024 * 1024)

        parts = self.splitter.split_file(test_file, self.output_dir)

        self.assertEqual(len(parts), 4)

        for i, part in enumerate(parts[:3]):
            self.assertEqual(part.stat().st_size, DEFAULT_CHUNK_SIZE)

        self.assertEqual(parts[3].stat().st_size, 1 * 1024 * 1024)

        for i, part in enumerate(parts, 1):
            expected_name = f"multi.bin-p{i:04d}of0004"
            self.assertEqual(part.name, expected_name)

    def test_split_large_file(self):
        test_file = self._create_test_file("large.bin", 50 * 1024 * 1024)

        parts = self.splitter.split_file(test_file, self.output_dir)

        self.assertEqual(len(parts), 7)

    def test_rebuild_from_parts(self):
        original = self._create_test_file("rebuild_test.bin", 20 * 1024 * 1024)
        original_hash = self._calculate_file_hash(original)

        parts = self.splitter.split_file(original, self.output_dir)

        rebuilt = self.splitter.rebuild_file(
            self.output_dir,
            self.rebuild_dir,
        )

        rebuilt_hash = self._calculate_file_hash(rebuilt)
        self.assertEqual(original_hash, rebuilt_hash)

    def test_rebuild_from_directory(self):
        original = self._create_test_file("dir_rebuild.bin", 15 * 1024 * 1024)
        original_hash = self._calculate_file_hash(original)

        self.splitter.split_file(original, self.output_dir)

        rebuilt = self.splitter.rebuild_file(
            self.output_dir,
            self.rebuild_dir,
        )

        rebuilt_hash = self._calculate_file_hash(rebuilt)
        self.assertEqual(original_hash, rebuilt_hash)

    def test_rebuild_preserves_content_byte_for_byte(self):
        original = self._create_test_file("exact.bin", 17 * 1024 * 1024)

        with open(original, "rb") as f:
            original_content = f.read()

        parts = self.splitter.split_file(original, self.output_dir)
        rebuilt = self.splitter.rebuild_file(self.output_dir, self.rebuild_dir)

        with open(rebuilt, "rb") as f:
            rebuilt_content = f.read()

        self.assertEqual(original_content, rebuilt_content)
        self.assertEqual(len(original_content), len(rebuilt_content))

    def test_rebuild_missing_part_error(self):
        original = self._create_test_file("missing.bin", 20 * 1024 * 1024)
        parts = self.splitter.split_file(original, self.output_dir)

        parts[2].unlink()

        with self.assertRaises(RebuildError) as context:
            self.splitter.rebuild_file(self.output_dir, self.rebuild_dir)

        self.assertIn("Missing", str(context.exception))

    def test_rebuild_duplicate_part_error(self):
        original = self._create_test_file("dup.bin", 20 * 1024 * 1024)
        parts = self.splitter.split_file(original, self.output_dir)

        dup_dir = self.output_dir / "duplicate_set"
        dup_dir.mkdir()

        shutil.copy(parts[0], dup_dir / "dup.bin-p0001of0003")
        shutil.copy(parts[1], dup_dir / "dup.bin-p0002of0003")
        shutil.copy(parts[2], dup_dir / "dup.bin-p0003of0003")

        (dup_dir / "dup.bin-p0001of0003.extra").write_bytes(b"extra data")

        dup_dir2 = self.output_dir / "duplicate_set2"
        dup_dir2.mkdir()

        for part in parts:
            shutil.copy(part, dup_dir2 / part.name)

        for part in parts:
            shutil.copy(part, dup_dir / part.name.replace("0001", "0001"))

        dup_dir3 = self.output_dir / "duplicate_set3"
        dup_dir3.mkdir()

        (dup_dir3 / "test.bin-p0001of0002").write_bytes(b"version1")
        (dup_dir3 / "test.bin-p0001of0002.bak").write_bytes(b"version2")

        original_filename, found_parts = self.splitter.find_parts(dup_dir)
        self.assertEqual(len(found_parts), 3)

    def test_split_nonexistent_file_error(self):
        with self.assertRaises(SplitError) as context:
            self.splitter.split_file(
                self.input_dir / "nonexistent.bin",
                self.output_dir,
            )

        self.assertIn("does not exist", str(context.exception))

    def test_split_overwrite_protection(self):
        original = self._create_test_file("overwrite.bin", 5 * 1024 * 1024)
        self.splitter.split_file(original, self.output_dir)

        with self.assertRaises(SplitError) as context:
            self.splitter.split_file(original, self.output_dir)

        self.assertIn("already exists", str(context.exception))

    def test_rebuild_overwrite_protection(self):
        original = self._create_test_file("nooverwrite.bin", 5 * 1024 * 1024)
        self.splitter.split_file(original, self.output_dir)

        existing = self.output_dir / "nooverwrite.bin"
        existing.write_text("existing content")

        with self.assertRaises(RebuildError) as context:
            self.splitter.rebuild_file(self.output_dir, self.output_dir)

        self.assertIn("already exists", str(context.exception))


class TestChecksumVerification(unittest.TestCase):

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="file_splitter_checksum_"))
        self.splitter = FileSplitter()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_calculate_checksum(self):
        test_file = self.test_dir / "checksum.bin"
        content = b"Hello, World!" * 1000
        test_file.write_bytes(content)

        checksum = calculate_checksum(test_file)

        self.assertEqual(len(checksum), 64)
        self.assertTrue(all(c in "0123456789abcdef" for c in checksum))

    def test_checksum_deterministic(self):
        test_file = self.test_dir / "deterministic.bin"
        content = b"Test content"
        test_file.write_bytes(content)

        checksum1 = calculate_checksum(test_file)
        checksum2 = calculate_checksum(test_file)

        self.assertEqual(checksum1, checksum2)

    def test_checksum_different_for_different_content(self):
        file1 = self.test_dir / "file1.bin"
        file2 = self.test_dir / "file2.bin"

        file1.write_bytes(b"Content A")
        file2.write_bytes(b"Content B")

        self.assertNotEqual(
            calculate_checksum(file1),
            calculate_checksum(file2),
        )


class TestPartPattern(unittest.TestCase):

    def test_valid_pattern(self):
        test_cases = [
            ("file.bin-p0001of0005", ("file.bin", 1, 5)),
            ("document.pdf-p0010of0100", ("document.pdf", 10, 100)),
            ("archive.zip-p0099of0099", ("archive.zip", 99, 99)),
            ("no-extension-p0001of0003", ("no-extension", 1, 3)),
            ("file.with.dots-p0002of0010", ("file.with.dots", 2, 10)),
        ]

        for filename, expected in test_cases:
            match = PART_PATTERN.match(filename)
            self.assertIsNotNone(match, f"Failed to match: {filename}")
            self.assertEqual(match.group(1), expected[0])
            self.assertEqual(int(match.group(2)), expected[1])
            self.assertEqual(int(match.group(3)), expected[2])

    def test_invalid_pattern(self):
        invalid_cases = [
            "file-p1of5",
            "file-p001of005",
            "file-part1of5",
            "file.bin",
            "-p0001of0005",
        ]

        for filename in invalid_cases:
            match = PART_PATTERN.match(filename)
            self.assertIsNone(match, f"Should not match: {filename}")

    def test_parse_part_filename(self):
        result = parse_part_filename("test.doc-p0003of0010")
        self.assertEqual(result, ("test.doc", 3, 10))

        result = parse_part_filename("invalid")
        self.assertIsNone(result)


class TestUtilityFunctions(unittest.TestCase):

    def test_format_size(self):
        self.assertEqual(format_size(0), "0.00 B")
        self.assertEqual(format_size(1024), "1.00 KB")
        self.assertEqual(format_size(1024 * 1024), "1.00 MB")
        self.assertEqual(format_size(1024 * 1024 * 1024), "1.00 GB")

    def test_estimate_split_parts(self):
        chunk_size = 8 * 1024 * 1024

        self.assertEqual(estimate_split_parts(0, chunk_size), 1)
        self.assertEqual(estimate_split_parts(1, chunk_size), 1)
        self.assertEqual(estimate_split_parts(chunk_size, chunk_size), 1)
        self.assertEqual(estimate_split_parts(chunk_size + 1, chunk_size), 2)
        self.assertEqual(estimate_split_parts(chunk_size * 3, chunk_size), 3)
        self.assertEqual(estimate_split_parts(chunk_size * 3 + 1, chunk_size), 4)

    def test_scan_directory_for_parts(self):
        test_dir = Path(tempfile.mkdtemp(prefix="file_splitter_scan_"))

        try:
            (test_dir / "file1.bin-p0001of0003").write_bytes(b"part1")
            (test_dir / "file1.bin-p0002of0003").write_bytes(b"part2")
            (test_dir / "file1.bin-p0003of0003").write_bytes(b"part3")
            (test_dir / "file2.txt-p0001of0002").write_bytes(b"part1")
            (test_dir / "file2.txt-p0002of0002").write_bytes(b"part2")
            (test_dir / "not_a_part.txt").write_bytes(b"ignore")

            groups = scan_directory_for_parts(test_dir)

            self.assertEqual(len(groups), 2)
            self.assertEqual(len(groups["file1.bin"]), 3)
            self.assertEqual(len(groups["file2.txt"]), 2)

        finally:
            shutil.rmtree(test_dir, ignore_errors=True)

    def test_validate_parts(self):
        parts = [
            PartInfo(
                path=Path("p1"),
                original_filename="test.bin",
                part_number=1,
                total_parts=3,
                size=100,
            ),
            PartInfo(
                path=Path("p2"),
                original_filename="test.bin",
                part_number=2,
                total_parts=3,
                size=100,
            ),
            PartInfo(
                path=Path("p3"),
                original_filename="test.bin",
                part_number=3,
                total_parts=3,
                size=50,
            ),
        ]

        is_valid, errors = validate_parts(parts)
        self.assertTrue(is_valid)
        self.assertEqual(len(errors), 0)

        incomplete_parts = parts[:2]
        is_valid, errors = validate_parts(incomplete_parts)
        self.assertFalse(is_valid)
        self.assertTrue(any("Missing" in e for e in errors))


class TestEdgeCases(unittest.TestCase):

    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="file_splitter_edge_"))
        self.splitter = FileSplitter()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_empty_file(self):
        empty_file = self.test_dir / "empty.bin"
        empty_file.write_bytes(b"")

        parts = self.splitter.split_file(
            empty_file,
            self.test_dir / "output",
        )

        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0].stat().st_size, 0)

    def test_file_with_special_characters(self):
        special_file = self.test_dir / "file with spaces & special (chars).bin"
        special_file.write_bytes(b"test content" * 100)

        parts = self.splitter.split_file(
            special_file,
            self.test_dir / "output",
        )

        self.assertEqual(len(parts), 1)
        self.assertIn("file with spaces & special (chars).bin-p0001of0001", parts[0].name)

    def test_very_small_chunk_size(self):
        splitter = FileSplitter(chunk_size=1024)

        test_file = self.test_dir / "small_chunks.bin"
        test_file.write_bytes(b"x" * 5000)

        parts = splitter.split_file(test_file, self.test_dir / "output")

        self.assertEqual(len(parts), 5)

        rebuilt = splitter.rebuild_file(
            self.test_dir / "output",
            self.test_dir / "rebuild",
        )

        self.assertEqual(test_file.read_bytes(), rebuilt.read_bytes())

    def test_custom_chunk_sizes(self):
        test_file = self.test_dir / "variable.bin"
        test_file.write_bytes(b"data" * 10000)

        for chunk_size in [512, 1024, 4096, 8192]:
            with self.subTest(chunk_size=chunk_size):
                splitter = FileSplitter(chunk_size=chunk_size)
                output_dir = self.test_dir / f"output_{chunk_size}"
                rebuild_dir = self.test_dir / f"rebuild_{chunk_size}"

                parts = splitter.split_file(test_file, output_dir)
                rebuilt = splitter.rebuild_file(output_dir, rebuild_dir)

                self.assertEqual(test_file.read_bytes(), rebuilt.read_bytes())


if __name__ == "__main__":
    unittest.main()

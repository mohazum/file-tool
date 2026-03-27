

import argparse
import sys
from pathlib import Path

from file_splitter import FileSplitter, SplitError, RebuildError
from file_splitter.utils import (
    scan_directory_for_parts,
    format_size,
    find_incomplete_sets,
)
from file_splitter.gui import run_app


def cli_split(args):
    input_path = Path(args.input)
    output_dir = Path(args.output) if args.output else input_path.parent

    if not input_path.exists():
        print(f"Error: Input file does not exist: {input_path}")
        return 1

    if not input_path.is_file():
        print(f"Error: Input path is not a file: {input_path}")
        return 1

    splitter = FileSplitter(chunk_size=args.chunk_size)

    def progress(current, total):
        percent = (current / total) * 100 if total > 0 else 0
        print(f"\rProgress: {percent:5.1f}%", end="", flush=True)

    splitter.progress_callback = progress

    try:
        print(f"Splitting {input_path.name} ({format_size(input_path.stat().st_size)})...")
        parts = splitter.split_file(input_path, output_dir)
        print(f"\n✓ Successfully created {len(parts)} part files in {output_dir}")
        return 0
    except SplitError as e:
        print(f"\n✗ Error: {e}")
        return 1


def cli_rebuild(args):
    search_path = Path(args.input)

    if not search_path.exists():
        print(f"Error: Path does not exist: {search_path}")
        return 1

    output_dir = Path(args.output) if args.output else None

    splitter = FileSplitter(chunk_size=args.chunk_size)

    def progress(current, total):
        percent = (current / total) * 100 if total > 0 else 0
        print(f"\rProgress: {percent:5.1f}%", end="", flush=True)

    splitter.progress_callback = progress

    try:
        # First, find parts
        original_filename, parts = splitter.find_parts(search_path)
        print(f"Found {len(parts)} parts for '{original_filename}'")

        # Rebuild
        print(f"Rebuilding {original_filename}...")
        rebuilt_path = splitter.rebuild_file(
            search_path,
            output_dir,
            verify_checksums=not args.no_verify,
        )
        print(f"\n✓ Successfully rebuilt '{original_filename}' to {rebuilt_path}")
        return 0

    except RebuildError as e:
        print(f"\n✗ Error: {e}")
        return 1


def cli_scan(args):
    directory = Path(args.directory)

    if not directory.is_dir():
        print(f"Error: Not a directory: {directory}")
        return 1

    groups = scan_directory_for_parts(directory)

    if not groups:
        print("No part files found in directory")
        return 0

    print(f"Found {len(groups)} file set(s):")
    print()

    for filename, parts in sorted(groups.items()):
        total = parts[0].total_parts if parts else 0
        existing = len(parts)
        status = "✓ Complete" if existing == total else f"✗ Missing {total - existing}/{total}"

        total_size = sum(p.size for p in parts)
        print(f"  {filename}")
        print(f"    Parts: {existing}/{total} ({status})")
        print(f"    Size: {format_size(total_size)}")
        print()

    # Check for incomplete sets
    incomplete = find_incomplete_sets(directory)
    if incomplete:
        print("Incomplete sets:")
        for filename, missing, total in incomplete:
            print(f"  {filename}: missing parts {missing}")

    return 0


def main():
    parser = argparse.ArgumentParser(
        description="File Splitter - Split and reassemble files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                          Launch GUI
  %(prog)s --cli split file.zip     Split file.zip into parts
  %(prog)s --cli rebuild folder     Rebuild file from parts in folder
  %(prog)s --cli scan folder        Scan folder for part sets
        """,
    )

    parser.add_argument(
        "--cli",
        action="store_true",
        help="Use command-line interface instead of GUI",
    )

    parser.add_argument(
        "-c", "--chunk-size",
        type=int,
        default=8 * 1024 * 1024,
        help="Chunk size in bytes (default: 8 MB)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # Split command
    split_parser = subparsers.add_parser("split", help="Split a file into parts")
    split_parser.add_argument("input", help="Input file to split")
    split_parser.add_argument("-o", "--output", help="Output directory")

    # Rebuild command
    rebuild_parser = subparsers.add_parser("rebuild", help="Rebuild file from parts")
    rebuild_parser.add_argument("input", help="Part file or folder containing parts")
    rebuild_parser.add_argument("-o", "--output", help="Output directory")
    rebuild_parser.add_argument(
        "--no-verify",
        action="store_true",
        help="Skip checksum verification",
    )

    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan directory for part sets")
    scan_parser.add_argument("directory", help="Directory to scan")

    args = parser.parse_args()

    # If no CLI flag, launch GUI
    if not args.cli:
        run_app()
        return 0

    # CLI mode
    if args.command == "split":
        return cli_split(args)
    elif args.command == "rebuild":
        return cli_rebuild(args)
    elif args.command == "scan":
        return cli_scan(args)
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())

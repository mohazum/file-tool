__version__ = "1.0.0"
__author__ = "File Splitter Team"

from .core import FileSplitter, SplitError, RebuildError, PartInfo
from .utils import calculate_checksum, validate_parts

__all__ = [
    "FileSplitter",
    "SplitError",
    "RebuildError",
    "PartInfo",
    "calculate_checksum",
    "validate_parts",
]

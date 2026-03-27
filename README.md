# File Splitter

A cross-platform desktop application for splitting large files into smaller chunks and reassembling them back into the original file.

## Features

- **Split files** into configurable chunk sizes (default: 8 MB)
- **Reassemble files** from split parts with automatic ordering
- **Byte-for-byte identical** reconstruction of original files
- **Checksum verification** for data integrity
- **Progress tracking** with real-time updates
- **Drag-and-drop** support for easy file selection
- **Cross-platform** - works on Windows, macOS, and Linux
- **GUI and CLI** interfaces
- **Streaming processing** for memory-efficient handling of large files

## Requirements

- Python 3.8 or higher
- tkinter (usually included with Python)

## Installation

### 1. Clone or Download

```bash
cd file-tool
```

### 2. Install Dependencies (Optional)

The application uses only Python standard library modules, so no additional dependencies are required. However, for enhanced drag-and-drop support, you can optionally install `tkinterdnd2`:

```bash
pip install tkinterdnd2
```

### 3. Verify Installation

Run the tests to verify everything works:

```bash
python -m pytest tests/ -v
```

Or using unittest:

```bash
python -m unittest discover tests/ -v
```

## Usage

### Graphical Interface (GUI)

Launch the application:

```bash
python main.py
```

**GUI Features:**
- **Browse buttons** to select input files and output folders
- **Chunk size selector** (1 MB to 64 MB, default 8 MB)
- **Split button** to divide a file into parts
- **Rebuild button** to reassemble parts into the original file
- **Progress bar** showing operation progress
- **Status log** with detailed operation messages
- **Drag-and-drop** files directly onto the window

### Command-Line Interface (CLI)

#### Split a File

```bash
python main.py --cli split path/to/largefile.zip
```

With custom output directory:

```bash
python main.py --cli split path/to/largefile.zip -o path/to/output
```

With custom chunk size (in bytes):

```bash
python main.py --cli split path/to/largefile.zip -c 16777216  # 16 MB
```

#### Rebuild from Parts

From a folder containing parts:

```bash
python main.py --cli rebuild path/to/parts/folder
```

From a specific part file:

```bash
python main.py --cli rebuild path/to/file.bin-p0001of0005
```

With custom output directory:

```bash
python main.py --cli rebuild path/to/parts -o path/to/output
```

Skip checksum verification (faster):

```bash
python main.py --cli rebuild path/to/parts --no-verify
```

#### Scan Directory for Part Sets

```bash
python main.py --cli scan path/to/folder
```

This shows all detected part sets and identifies any incomplete sets.

## File Naming Convention

Split parts follow this naming pattern:

```
<original_filename>-p<NNNN>of<TTTT>
```

Where:
- `<original_filename>` - The original file name (including extension)
- `<NNNN>` - Part number, zero-padded to 4 digits
- `<TTTT>` - Total parts, zero-padded to 4 digits

**Examples:**
```
document.pdf-p0001of0005
document.pdf-p0002of0005
document.pdf-p0003of0005
document.pdf-p0004of0005
document.pdf-p0005of0005

archive.zip-p0001of0012
...
archive.zip-p0012of0012
```

## How It Works

### Split Logic

1. **File Analysis**: The input file size is analyzed to determine the number of chunks needed.

2. **Streaming Read**: The file is read in chunks (default 8 MB) using streaming to avoid loading the entire file into memory.

3. **Part Creation**: Each chunk is written to a separate part file with the naming convention `<name>-p<NNNN>of<TTTT>`.

4. **Progress Tracking**: Progress is reported as bytes are processed.

### Rebuild Logic

1. **Part Discovery**: The application scans the specified path (file or directory) for files matching the part naming pattern.

2. **Validation**: Parts are validated for:
   - Consistent original filename
   - Consistent total part count
   - No missing parts in the sequence
   - No duplicate part numbers

3. **Ordered Assembly**: Parts are sorted by part number and streamed sequentially into the output file.

4. **Verification** (optional): SHA256 checksums can be calculated for each part during rebuild.

### Memory Efficiency

Both split and rebuild operations use streaming:
- Files are never fully loaded into memory
- Only one chunk is processed at a time
- Suitable for files of any size (GBs or TBs)

## Project Structure

```
file-tool/
├── main.py                 # Application entry point
├── file_splitter/          # Main package
│   ├── __init__.py         # Package initialization
│   ├── core.py             # Core split/rebuild logic
│   ├── gui.py              # Tkinter GUI implementation
│   └── utils.py            # Utility functions
├── tests/                  # Test suite
│   ├── __init__.py
│   └── test_splitter.py    # Unit tests
├── README.md               # This file
├── requirements.txt        # Dependencies (minimal)
└── build.py                # Build/packaging script
```

## Running Tests

```bash
# Using pytest
pip install pytest
pytest tests/ -v

# Using unittest (built-in)
python -m unittest discover tests/ -v
```

## Packaging / Building Standalone Executables

### Using PyInstaller

PyInstaller creates standalone executables that don't require Python installation.

#### Install PyInstaller

```bash
pip install pyinstaller
```

#### Build for Current Platform

```bash
# Windows
pyinstaller --onefile --windowed --name "FileSplitter" --icon=icon.ico main.py

# macOS
pyinstaller --onefile --windowed --name "FileSplitter" --icon=icon.icns main.py

# Linux
pyinstaller --onefile --windowed --name "FileSplitter" main.py
```

The executable will be in the `dist/` folder.

#### Build for Multiple Platforms

You need to run PyInstaller on each target platform:

```bash
# On Windows
pyinstaller --onefile --windowed --name "FileSplitter-Windows" main.py

# On macOS
pyinstaller --onefile --windowed --name "FileSplitter-macOS" main.py

# On Linux
pyinstaller --onefile --windowed --name "FileSplitter-Linux" main.py
```

### Using the Build Script

A convenience build script is provided:

```bash
python build.py
```

This will create executables with appropriate settings for your platform.

## Troubleshooting

### GUI Not Starting

Ensure tkinter is installed:

```bash
# Ubuntu/Debian
sudo apt-get install python3-tk

# Fedora
sudo dnf install python3-tkinter

# macOS (with Homebrew)
brew install python-tk

# Windows
# tkinter is included with standard Python installation
```

### Permission Errors

Ensure you have write permissions to the output directory.

### Large File Handling

For very large files (100+ GB), ensure:
- Sufficient disk space for parts
- File system supports large files (NTFS, APFS, ext4, etc.)
- FAT32 has a 4GB file size limit

## License

This project is provided as-is for educational and practical use.

## Contributing

Contributions are welcome! Please ensure:
- Code follows existing style conventions
- Tests pass before submitting
- New features include tests

# Mohazum's File Splitter

A simple, portable desktop application for splitting large files into smaller chunks and reassembling them back.

**No installation required** — just download and run!

---

## Download

Get the latest version from the [Releases](https://github.com/mohazum/file-tool/releases) page.

- **Windows**: Download `FileSplitter-windows.exe`
- No setup needed — just double-click to run!

---

## Quick Start

### Split a Large File

1. Open File Splitter
2. Click **File** and select the file you want to split
3. (Optional) Choose a chunk size from the dropdown
4. Click **Split File**
5. The file will be split into parts in the same folder

### Reassemble Parts

1. Open File Splitter
2. Click **Parts** and select all the part files (or **📁 Folder** to select the folder)
3. Click **Rebuild File**
4. The original file will be reconstructed!

---

## Features

- **Split large files** into smaller, manageable chunks
- **Reassemble files** automatically in the correct order
- **Checksum verification** to ensure data integrity
- **Progress tracking** with real-time updates
- **Drag-and-drop** support — just drop files onto the window
- **Portable** — no installation, no registry changes
- **Handles any file size** — works with GBs or TBs

---

## Chunk Sizes

Choose from preset chunk sizes:
- 1 MB, 2 MB, 4 MB, 8 MB (default), 16 MB, 32 MB, 64 MB

**Tip:** Use smaller chunks for easier sharing (email attachments, USB drives). Use larger chunks for fewer files.

---

## File Naming

Split parts are named automatically:

```
originalfile.zip-p0001of0005
originalfile.zip-p0002of0005
originalfile.zip-p0003of0005
originalfile.zip-p0004of0005
originalfile.zip-p0005of0005
```

Just keep all parts in the same folder — the app will find and reassemble them automatically.

---

## Tips

- **Keep all parts together** — you need ALL parts to rebuild the file
- **Don't rename parts** — the app uses the names to identify the order
- **Same chunk size** — use the same chunk size when rebuilding that was used for splitting
- **Large files** — make sure you have enough disk space for both the parts and the rebuilt file

---

## Troubleshooting

### "Missing parts" error
Make sure all part files are in the same folder. Check that none were deleted or moved.

### "Wrong Operation" warning
If you selected a part file by accident, use **Rebuild File** instead of **Split File**.

### App won't start
- Make sure you downloaded the correct version for your OS
- On Windows, you may need to click "More info" → "Run anyway" (this is normal for unsigned apps)

---

## Support

Found a bug or have a suggestion? Open an issue on the [GitHub repository](https://github.com/mohazum/file-tool/issues).

---

## License

This project is provided as-is for educational and practical use.

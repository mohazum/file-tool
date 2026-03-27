

import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def get_platform_name() -> str:
    system = platform.system()
    machine = platform.machine()

    if system == "Windows":
        return "windows"
    elif system == "Darwin":
        if machine == "arm64":
            return "macos-arm64"
        return "macos-intel"
    elif system == "Linux":
        return "linux"
    else:
        return system.lower()


def check_pyinstaller() -> bool:
    try:
        import PyInstaller
        return True
    except ImportError:
        return False


def install_pyinstaller():
    print("Installing PyInstaller...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])


def clean_build():
    print("Cleaning build artifacts...")

    dirs_to_remove = ["build", "dist", "__pycache__"]
    for dir_name in dirs_to_remove:
        dir_path = Path(dir_name)
        if dir_path.exists():
            shutil.rmtree(dir_path)
            print(f"  Removed: {dir_name}")

    spec_file = Path("FileSplitter.spec")
    if spec_file.exists():
        spec_file.unlink()
        print(f"  Removed: {spec_file}")

    for pycache in Path(".").rglob("__pycache__"):
        shutil.rmtree(pycache)

    print("Clean complete.")


def generate_spec_file():
    print("Generating spec file...")

    spec_content = '''# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        'tkinter',
        'tkinter.ttk',
        'tkinter.filedialog',
        'tkinter.messagebox',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='FileSplitter',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
'''

    with open("FileSplitter.spec", "w") as f:
        f.write(spec_content)

    print("Spec file created: FileSplitter.spec")


def build_executable(onefile: bool = True, windowed: bool = True):

    if not check_pyinstaller():
        print("PyInstaller not found. Installing...")
        install_pyinstaller()

    platform_name = get_platform_name()
    exe_name = f"FileSplitter-{platform_name}"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--name",
        exe_name,
    ]

    if onefile:
        cmd.append("--onefile")

    if windowed:
        cmd.append("--windowed")

    cmd.extend([
        "--hidden-import", "tkinter",
        "--hidden-import", "tkinter.ttk",
        "--hidden-import", "tkinter.filedialog",
        "--hidden-import", "tkinter.messagebox",
    ])

    icon_files = ["icon.ico", "icon.icns", "icon.png"]
    for icon in icon_files:
        if Path(icon).exists():
            if platform.system() == "Windows" and icon.endswith(".ico"):
                cmd.extend(["--icon", icon])
                break
            elif platform.system() == "Darwin" and icon.endswith(".icns"):
                cmd.extend(["--icon", icon])
                break

    cmd.append("main.py")

    print(f"Building executable for {platform_name}...")
    print(f"Command: {' '.join(cmd)}")

    try:
        subprocess.check_call(cmd)
        
        releases_dir = Path("releases")
        releases_dir.mkdir(exist_ok=True)
        
        exe_path = Path("dist") / exe_name
        if platform.system() == "Windows":
            exe_path = exe_path.with_suffix(".exe")
        
        if exe_path.exists():
            dest_path = releases_dir / exe_path.name
            shutil.copy2(exe_path, dest_path)
            print("\n" + "=" * 50)
            print("Build successful!")
            print(f"Executable copied to: {dest_path}")
            print("=" * 50)
        else:
            print(f"\nBuild completed but executable not found at: {exe_path}")
            sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"\nBuild failed with error: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Build File Splitter executable"
    )
    parser.add_argument(
        "--spec",
        action="store_true",
        help="Generate spec file only",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Clean build artifacts",
    )
    parser.add_argument(
        "--no-onefile",
        action="store_true",
        help="Build as directory instead of single file",
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="Include console window (for debugging)",
    )

    args = parser.parse_args()

    if args.clean:
        clean_build()
        return

    if args.spec:
        generate_spec_file()
        return

    build_executable(
        onefile=not args.no_onefile,
        windowed=not args.console,
    )


if __name__ == "__main__":
    main()

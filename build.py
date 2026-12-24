"""Builds the app with PyInstaller on macOS, Windows or Linux.

    python build.py

PyInstaller cannot cross-compile, so run this on the system the build is for.
Result:
    macOS    dist/ASDF to FITS.app
    Windows  dist/ASDF to FITS/ASDF to FITS.exe
    Linux    dist/ASDF to FITS/ASDF to FITS
"""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_NAME = "ASDF to FITS"

# ASDF finds its schemas and converters through package entry points and data files,
# which PyInstaller only picks up when told to collect each package whole.
COLLECT = [
    "asdf",
    "asdf_astropy",
    "asdf_standard",
    "asdf_transform_schemas",
    "asdf_coordinates_schemas",
    "asdf_wcs_schemas",
    "rad",
    "roman_datamodels",
    "gwcs",
]


def main() -> int:
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed",
        "--name", APP_NAME,
        "--add-data", f"icon.png{os.pathsep}.",  # window icon on Windows and Linux
    ]
    if sys.platform == "darwin":
        args += ["--icon", "icon.icns", "--osx-bundle-identifier", "com.local.asdftofits"]
    elif sys.platform == "win32":
        args += ["--icon", "icon.ico"]
    for package in COLLECT:
        args += ["--collect-all", package]
    args.append("asdf_to_fits.py")
    return subprocess.run(args, cwd=HERE).returncode


if __name__ == "__main__":
    sys.exit(main())

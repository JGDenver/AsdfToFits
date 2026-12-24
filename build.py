"""Builds the app with PyInstaller on macOS, Windows or Linux.

    python build.py

PyInstaller cannot cross-compile, so run this on the system the build is for.
Result:
    macOS    dist/ASDF to FITS.app
    Windows  dist/ASDF to FITS/ASDF to FITS.exe
    Linux    dist/ASDF to FITS/ASDF to FITS
"""

import os
import shutil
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


NOTICES = ["LICENSE", "THIRD_PARTY_LICENSES.txt"]


def main() -> int:
    # Licence texts for everything that gets packaged, from this system's packages.
    made = subprocess.run([sys.executable, "make_notices.py"], cwd=HERE).returncode
    if made != 0:
        return made
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--windowed",
        "--name", APP_NAME,
        "--add-data", f"icon.png{os.pathsep}.",  # window icon on Windows and Linux
    ]
    for notice in NOTICES:  # inside the app, where its Licences link finds them
        args += ["--add-data", f"{notice}{os.pathsep}."]
    if sys.platform == "darwin":
        args += ["--icon", "icon.icns", "--osx-bundle-identifier", "com.local.asdftofits"]
    elif sys.platform == "win32":
        args += ["--icon", "icon.ico"]
    for package in COLLECT:
        args += ["--collect-all", package]
    args.append("asdf_to_fits.py")
    built = subprocess.run(args, cwd=HERE).returncode
    if built == 0 and sys.platform != "darwin":
        # Also at the top of the app folder, where someone unpacking it will see them.
        for notice in NOTICES:
            shutil.copy2(HERE / notice, HERE / "dist" / APP_NAME / notice)
    return built


if __name__ == "__main__":
    sys.exit(main())

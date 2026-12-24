"""Builds the app with PyInstaller on macOS, Windows or Linux.

    python build.py
    python build.py --print-version      (prints the app's version and stops)

The version comes from __version__ in asdf_to_fits.py. It is written into the macOS app's
Info.plist and the Windows program's file properties.

PyInstaller cannot cross-compile, so run this on the system the build is for.
Result:
    macOS    dist/ASDF to FITS.app
    Windows  dist/ASDF to FITS/ASDF to FITS.exe
    Linux    dist/ASDF to FITS/ASDF to FITS
"""

import os
import plistlib
import re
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

WINDOWS_VERSION_INFO = """\
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={numbers}, prodvers={numbers},
    mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)
  ),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', '{name}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{name}'),
      StringStruct('OriginalFilename', '{name}.exe'),
      StringStruct('ProductName', '{name}'),
      StringStruct('ProductVersion', '{version}'),
      StringStruct('LegalCopyright', 'BSD 3-Clause licence'),
    ])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def app_version() -> str:
    source = (HERE / "asdf_to_fits.py").read_text(encoding="utf-8")
    found = re.search(r'^__version__ = "(\d+\.\d+\.\d+)"$', source, re.MULTILINE)
    if not found:
        sys.exit("asdf_to_fits.py has no __version__ of the form MAJOR.MINOR.PATCH")
    return found.group(1)


def stamp_mac_app(version: str) -> int:
    """Put the version in the app's Info.plist, then re-sign, since that file is signed."""
    app = HERE / "dist" / f"{APP_NAME}.app"
    plist = app / "Contents" / "Info.plist"
    with plist.open("rb") as f:
        info = plistlib.load(f)
    info["CFBundleShortVersionString"] = version
    info["CFBundleVersion"] = version
    with plist.open("wb") as f:
        plistlib.dump(info, f)
    return subprocess.run(["codesign", "-s", "-", "--force", "--deep", str(app)]).returncode


def main() -> int:
    version = app_version()
    if "--print-version" in sys.argv[1:]:
        print(version)
        return 0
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
        numbers = tuple(int(n) for n in version.split(".")) + (0,)
        (HERE / "version_info.txt").write_text(
            WINDOWS_VERSION_INFO.format(numbers=numbers, version=version, name=APP_NAME),
            encoding="utf-8",
        )
        args += ["--icon", "icon.ico", "--version-file", "version_info.txt"]
    for package in COLLECT:
        args += ["--collect-all", package]
    args.append("asdf_to_fits.py")
    built = subprocess.run(args, cwd=HERE).returncode
    if built == 0 and sys.platform == "darwin":
        built = stamp_mac_app(version)
    if built == 0 and sys.platform != "darwin":
        # Also at the top of the app folder, where someone unpacking it will see them.
        for notice in NOTICES:
            shutil.copy2(HERE / notice, HERE / "dist" / APP_NAME / notice)
    return built


if __name__ == "__main__":
    sys.exit(main())

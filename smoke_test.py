"""Checks a packaged build: converts the sample files, then starts the window.

    python build.py && python smoke_test.py

Needs astropy and numpy in the Python that runs it (to read the results back).
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_NAME = "ASDF to FITS"
SAMPLES = {
    "fake_image": (64, 64),
    "fake_ramp": (4, 32, 32),
    "plain_roman": (48, 48),
    "fake_mosaic": (64, 64),
}
# What the header of the converted fake_mosaic sample must contain (see make_samples.py).
MOSAIC_HEADER = {
    "CTYPE1": "RA---TAN",
    "CTYPE2": "DEC--TAN",
    "CRPIX1": -99.5,
    "CRPIX2": 201.5,
    "CRVAL1": 160.0,
    "CRVAL2": -57.2,
    "CD1_1": -0.055 / 3600,
    "CD2_2": 0.055 / 3600,
    "TELESCOP": "ROMAN",
    "INSTRUME": "WFI",
    "FILTER": "F062",
    "EXPTIME": 1200.0,
    "DATE-OBS": "2026-10-23T06:00:00.000",
    "DATE-END": "2026-10-23T06:30:00.000",
    "DATE-AVG": "2026-10-23T06:15:00.000",
    "BUNIT": "MJy/sr",
    "PIXSCALE": 0.055,
    "PROGRAM": 99999,
    "PRODTYPE": "p_visit_coadd",
}


def executable() -> Path:
    if sys.platform == "darwin":
        return HERE / "dist" / f"{APP_NAME}.app" / "Contents" / "MacOS" / APP_NAME
    name = APP_NAME + (".exe" if sys.platform == "win32" else "")
    return HERE / "dist" / APP_NAME / name


def main() -> int:
    import asdf
    import numpy as np
    from astropy.io import fits

    exe = executable()
    if not exe.exists():
        print(f"no build found at {exe}")
        return 1

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        for name, shape in SAMPLES.items():
            src = HERE / "samples" / f"{name}.asdf"
            dst = Path(tmp) / f"{name}.fits"
            done = subprocess.run([str(exe), "--convert", str(src), str(dst)], timeout=300)
            if done.returncode != 0 or not dst.exists():
                print(f"FAIL {name}: exit code {done.returncode}, output written: {dst.exists()}")
                return 1
            with asdf.open(src) as af:
                expected = np.asarray(af.tree["roman"]["data"])
            got = fits.getdata(dst, memmap=False)  # no memory map: Windows cannot delete a mapped file
            if got.shape != shape or not np.array_equal(got, expected):
                print(f"FAIL {name}: FITS data does not match the source array")
                return 1
            print(f"ok   {name} {got.shape}")

        header = fits.getheader(Path(tmp) / "fake_mosaic.fits")
        for key, expected in MOSAIC_HEADER.items():
            got = header.get(key)
            same = got == expected if isinstance(expected, str) else (
                got is not None and abs(got - expected) <= 1e-9 * max(1.0, abs(expected))
            )
            if not same:
                print(f"FAIL header {key}: expected {expected!r}, got {got!r}")
                return 1
        print("ok   coordinates and metadata are in the FITS header")

        again = subprocess.run(
            [str(exe), "--convert", str(HERE / "samples" / "fake_image.asdf"),
             str(Path(tmp) / "fake_image.fits")],
            timeout=300,
        )
        if again.returncode != 1:
            print(f"FAIL existing output should be refused with exit code 1, got {again.returncode}")
            return 1
        print("ok   existing output is not overwritten")

    if sys.platform == "darwin":
        bundled = exe.parent.parent / "Resources"
    else:
        bundled = exe.parent / "_internal"
    for notice in ("LICENSE", "THIRD_PARTY_LICENSES.txt"):
        if not (bundled / notice).is_file():
            print(f"FAIL {notice} is missing from the build")
            return 1
    text = (bundled / "THIRD_PARTY_LICENSES.txt").read_text(encoding="utf-8")
    for needed in ("GNU LESSER GENERAL PUBLIC LICENSE", "astropy", "roman_datamodels", "numpy"):
        if needed not in text:
            print(f"FAIL the licence file in the build does not mention {needed}")
            return 1
    print("ok   licence texts are in the build")

    version = subprocess.run(
        [sys.executable, str(HERE / "build.py"), "--print-version"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    for doc in ("INSTALL-PIP.md", "README.md"):
        if f"archive/refs/tags/v{version}.zip" not in (HERE / doc).read_text(encoding="utf-8"):
            print(f"FAIL {doc} does not give the pipx address for version {version}")
            return 1
    if sys.platform == "darwin":
        import plistlib

        with (exe.parent.parent / "Info.plist").open("rb") as f:
            stamped = plistlib.load(f).get("CFBundleShortVersionString")
        if stamped != version:
            print(f"FAIL the app says version {stamped}, the source says {version}")
            return 1
    if sys.platform != "win32":  # the Windows program has no console to print to
        said = subprocess.run([str(exe), "--version"], capture_output=True, text=True, timeout=300)
        if said.stdout.strip() != f"{APP_NAME} {version}":
            print(f"FAIL --version printed {said.stdout.strip()!r}")
            return 1
    print(f"ok   version {version}")

    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    gui = subprocess.run([str(exe), "--smoke-gui"], env=env, timeout=300)
    if gui.returncode != 0:
        print(f"FAIL window start-up: exit code {gui.returncode}")
        return 1
    print("ok   window starts")
    return 0


if __name__ == "__main__":
    sys.exit(main())

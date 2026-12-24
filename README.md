# ASDF to FITS

A small desktop app that converts Nancy Grace Roman Space Telescope `.asdf` files to
`.fits`, for macOS, Windows and Linux.

It writes the science image of each file into a FITS file that tools such as DS9, Siril,
PixInsight, ASTAP or astropy can open. The FITS header carries the **sky coordinates**, so
the image is already plate solved, and the main details of the observation: telescope,
filter, exposure time, dates and programme. See
[What is in the FITS file](#what-is-in-the-fits-file) for the full list and for what is
left out.

## Features

- **Add files three ways:** the Add Files button, the Add Folder button (searches the folder
  and all its subfolders for `.asdf` files), or drag files and folders onto the window.
- **Batch conversion:** convert any number of files in one go, with a progress bar, a log
  line per file, and a Stop button.
- **Choose where results go:** by default each `.fits` file is saved beside its `.asdf`
  file with the same name. *Save to* sends everything to one folder instead.
- **Rename outputs:** double-click a name in the *Save as* column. `.fits` is added if you
  leave it off.
- **Safe by default:** an existing `.fits` file is skipped, not replaced, unless you tick
  *Overwrite existing .fits files*.
- **Handles more than one kind of Roman file:** files are opened with `roman_datamodels`.
  If that fails (for example with some simulated products), the app reads the file with the
  plain `asdf` library instead and marks the log line `[read with plain asdf]`.
- **Nothing to install:** Python and every library are inside the app.
- **Works offline:** conversion never uses the network. The links at the bottom of the
  window (MAST Roman search, Roman commissioning datasets) open in your browser.
- **Command-line mode** for scripts: see [Command line](#command-line).

## Getting the app

Download the file for your system from the repository's **Releases** page, or run or
build it from source (see [Running from source](#running-from-source)).

The file names include the version, shown here as `X.Y.Z`. The app shows its version in
the window title.

| System | Download | How to start it |
|---|---|---|
| Mac with Apple Silicon | `ASDF-to-FITS-X.Y.Z-macOS-arm64.zip` | Unzip, move *ASDF to FITS* to Applications, open it |
| Mac with Intel | `ASDF-to-FITS-X.Y.Z-macOS-Intel.zip` | Same |
| Windows, 64-bit | `ASDF-to-FITS-X.Y.Z-Windows-x64.zip` | Unzip, open the *ASDF to FITS* folder, run `ASDF to FITS.exe` |
| Linux, Intel or AMD | `ASDF-to-FITS-X.Y.Z-Linux-x64.tar.gz` | Unpack, run `ASDF to FITS` inside the *ASDF to FITS* folder |
| Linux, ARM | `ASDF-to-FITS-X.Y.Z-Linux-arm64.tar.gz` | Same |

On Linux, `uname -m` tells you which one you need: `x86_64` is Intel or AMD, `aarch64` is
ARM (including Linux virtual machines on Apple Silicon Macs).

On Windows and Linux, keep the `_internal` folder next to the program. The program does
not run without it.

### Or install it with pipx

If you already use Python (3.12 or later), you can install the app as a Python program
instead of downloading it. macOS and Windows show no security warning this way.

**[Step-by-step pipx instructions for macOS, Windows and Linux, including how to
uninstall: INSTALL-PIP.md](INSTALL-PIP.md)**

In short, once pipx is set up:

```
pipx install https://github.com/JGDenver/AsdfToFits/archive/refs/tags/v0.2.1.zip
asdf-to-fits
```

## Using it

1. Add `.asdf` files (button, folder or drag and drop).
2. Optionally rename outputs or choose a *Save to* folder.
3. Press **Convert**. The log shows one line per file:
   - `✓` converted, with the image dimensions
   - `–` skipped, because the output already exists
   - `✗` failed, with the reason

## What is in the FITS file

One image, the science array (`data`), in the primary HDU, and a header with:

| Header entries | Meaning |
|---|---|
| `CTYPE`, `CRPIX`, `CRVAL`, `CD`, `RADESYS` | Sky coordinates (WCS), ICRS |
| `RA`, `DEC`, `PIXSCALE` | Image centre in degrees, pixel size in arcseconds |
| `TELESCOP`, `INSTRUME`, `DETECTOR`, `FILTER` | Roman, WFI, detector (single images), filter |
| `EXPTIME` | Exposure time in seconds |
| `DATE-OBS`, `DATE-END`, `DATE-AVG` | Start, end and (mosaics) midpoint, in UTC |
| `BUNIT`, `PHOTMJSR` | Brightness unit; for DN/s images, the factor to MJy/sr |
| `PROGRAM`, `TITLE`, `PRODTYPE`, `SKYCELL` | Programme number and title, product type, mosaic sky cell |
| `ORIGIN`, `CALSOFT`, `CALVER` | Where and with what software the Roman file was made |
| `ORIGFILE`, `CREATOR` | The source `.asdf` file and the version of this app |

Anything the Roman file does not contain is left out of the header.

**How accurate the coordinates are.** The log line for each file says which case applied:

- `coordinates: exact`: mosaics (coadds) use a plain tangent-plane projection, which FITS
  stores exactly.
- `coordinates: fitted to within N pixel`: single-detector images include the telescope's
  optical distortion, which FITS cannot store directly. It is fitted with the standard SIP
  convention (`CTYPE` ends in `-SIP`), and the remaining error is recorded as `WCSFITER`.
  On a real calibrated image the fit was within 0.001 pixel. Software that ignores SIP
  terms will be off by up to a few pixels at the image edges.
- `no coordinates in this file`: the Roman file has none, for example uncalibrated ramps.

Every coordinate header is checked against the Roman original across the image before it
is written; if it disagrees by more than half a pixel it is left out and the log says so.

**Brightness units.** Mosaics are in MJy/sr. Single images are in MJy/sr if the Roman
pipeline's flux step has run, otherwise in DN/s, with `PHOTMJSR` giving the conversion.

### What is not converted

- **Error, weight, variance and data-quality arrays.**
- **The rest of the Roman metadata**: per-exposure details of a mosaic's inputs, pointing
  and guide-star data, reference files, calibration logs.

If you need these, keep the `.asdf` file and read it with
[`roman_datamodels`](https://github.com/spacetelescope/roman_datamodels).

## Problems you might run into

### Opening the app

- **macOS says "ASDF to FITS.app" Not Opened: "Apple could not verify…".** The builds are
  not signed and notarised with an Apple developer certificate, so macOS blocks them the
  first time. The app is not damaged. To allow it:
  1. Press **Done** in the warning (not *Move to Trash*).
  2. Open **System Settings > Privacy & Security** and scroll down to *Security*.
  3. Next to the message about "ASDF to FITS", press **Open Anyway**, then confirm.

  This is needed once. On macOS 15 and later, right-clicking and choosing *Open* no longer
  gets past this warning. If you are comfortable with Terminal, this does the same thing:
  `xattr -dr com.apple.quarantine "/Applications/ASDF to FITS.app"`

  To avoid the warning altogether, [install with pipx](INSTALL-PIP.md).
- **Windows shows "Windows protected your PC".** Same cause. Choose *More info*, then
  *Run anyway*. Some antivirus programs also flag apps packaged this way.
- **Linux: nothing happens, or an error mentions the `xcb` platform plugin.** Qt needs a
  few system libraries. On Debian or Ubuntu: `sudo apt install libxcb-cursor0`. The Intel/AMD
  build is made on Ubuntu 22.04 and will not start on much older distributions. The ARM
  build needs a newer system: Ubuntu 24.04, Debian 13, Fedora 40 or later (glibc 2.39).
- **Wrong Mac build.** The Intel build runs on Apple Silicon only through Rosetta, and the
  Apple Silicon build does not run on Intel Macs at all.
- **The app is large** (about 300 MB) because it carries Python and the scientific
  libraries.

### Converting

- **The first file takes several seconds.** The Roman libraries load when the first
  conversion starts, not when the window opens. Later files are faster.
- **A file is skipped.** A `.fits` file with that name already exists. Tick *Overwrite
  existing .fits files*, rename the output, or choose another *Save to* folder.
- **"another file in this batch is already saved as…"** Two inputs would produce the same
  output file, usually files with the same name from different folders sent to one
  *Save to* folder. Rename one of them in the *Save as* column.
- **A file fails with both readers.** The log shows why `roman_datamodels` and plain `asdf`
  each failed. Usual causes: the file is not a Roman product, it has no `data` array (some
  catalogue and reference products do not), it is truncated or still downloading, or it
  was written with a newer Roman schema than the libraries in this build understand.
- **Very large files.** Each array is loaded fully into memory before it is written, so a
  file needs roughly its own size in free memory.
- **The output is a cube, not an image.** Ramp and other multi-dimensional products are
  written with all their dimensions. Some viewers show only the first plane.

### How far this has been tested

- Conversion, coordinates and header have been checked on real Roman commissioning data:
  visit mosaics (coadds) in three filters and one single-detector calibrated image. Other
  product types have not been tried.
- Unit tests cover file naming, the header, and both kinds of coordinates, and run on
  every build.
- Every build is checked automatically: it must convert the samples correctly, write the
  expected coordinates and header, refuse to overwrite, and open its window.
- The window, including drag and drop, has been used by hand on an Apple Silicon Mac, on
  Windows 11, and on Linux on ARM (Ubuntu 26.04). The Intel Mac and Linux x64 builds have
  not yet been tried by hand.

Please report problems in the repository's Issues, with the log line for the file.

## Command line

The same conversion without the window:

```
asdf_to_fits.py --convert input.asdf output.fits [--overwrite]
```

With a packaged app, use the program inside it, for example on macOS:

```
"/Applications/ASDF to FITS.app/Contents/MacOS/ASDF to FITS" --convert input.asdf output.fits
```

It exits with 0 on success and 1 on failure, including when the output already exists and
`--overwrite` was not given. The Windows program prints nothing to the console; check for
the output file or the exit code.

## Running from source

Needs Python 3.12.

```
python3.12 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements-lock.txt
.venv/bin/python asdf_to_fits.py
```

On Windows the paths are `.venv\Scripts\pip` and `.venv\Scripts\python`.

`requirements-lock.txt` pins every package, for every system, with a hash that pip checks
on download. It is generated from the short list in `requirements.txt`; after changing
that list, regenerate it with [uv](https://docs.astral.sh/uv/):

```
uv pip compile requirements.txt --universal --generate-hashes --python-version 3.12 --no-header -o requirements-lock.txt
```

To run the unit tests, then build and check the app for the system you are on
(PyInstaller cannot build for another system):

```
.venv/bin/python -m unittest discover -s tests
.venv/bin/python build.py          # result in dist/
.venv/bin/python smoke_test.py     # checks the build
```

On a Mac, `./build.sh` builds and then installs the app into `/Applications`.

| File | Purpose |
|---|---|
| `asdf_to_fits.py` | The whole app |
| `build.py` | Builds the app on any system |
| `pyproject.toml` | Lets pip install the app |
| `INSTALL-PIP.md` | Step-by-step pipx install and uninstall |
| `build.sh` | macOS: build, install into `/Applications`, sign locally |
| `tests/` | Unit tests for the conversion code |
| `smoke_test.py` | Checks a finished build |
| `requirements.txt`, `requirements-lock.txt` | Top-level packages, and the full hash-pinned list |
| `make_notices.py` | Collects third-party licence texts into each build |
| `make_icon.py` | Draws the icon |
| `samples/` | Small synthetic test files, not telescope data |
| `make_samples.py` | Regenerates `samples/fake_mosaic.asdf` |
| `.github/workflows/build.yml` | Builds and checks every version on GitHub |

## Notes for developers and forks

### Windows on ARM

There is no native Windows-on-ARM build. ARM Windows 11 PCs can run the 64-bit Windows
build through Windows' built-in x64 emulation, although that has not been tested.

A native build is blocked by two dependencies. As of 2026-12-24, at the versions this
project pins:

| Library | Native Windows-ARM package on PyPI |
|---|---|
| `pyarrow` 27.0.0 | **No** |
| `pyerfa` 2.0.1.5 | **No** |
| numpy, scipy, astropy, PySide6, shiboken6, lz4, PyYAML, PyInstaller | Yes |

`roman_datamodels` requires `pyarrow`, and `astropy` requires `pyerfa`, so neither can be
left out. Without ready-made packages both would have to be compiled from source on
Windows ARM, and compiling `pyarrow` there is a large job.

If you want to try a native build:

1. Check whether newer `pyarrow` and `pyerfa` releases publish `win_arm64` files on PyPI.
   If they do, update the pins in `requirements.txt`.
2. Add a Windows ARM runner to the matrix in `.github/workflows/build.yml`. `build.py` and
   `smoke_test.py` need no changes.

## Versions and releases

Versions follow [Semantic Versioning](https://semver.org): `MAJOR.MINOR.PATCH`. While the
major number is 0 the app is still in early development. Changes are listed in
[CHANGELOG.md](CHANGELOG.md).

To make a release:

1. Set `__version__` in `asdf_to_fits.py`, change the version in the pipx addresses in
   `INSTALL-PIP.md`, `README.md` and `pyproject.toml` to match, and add a section to
   `CHANGELOG.md`.
2. Commit, then tag that commit `v` plus the version and push the tag:
   `git tag v0.3.0 && git push origin main v0.3.0`
3. GitHub builds and checks every app and publishes them on the Releases page. The
   build stops if the tag and `__version__` disagree.

## Licence

BSD 3-Clause; see [LICENSE](LICENSE).

The packaged apps include Python, Qt and scientific libraries under their own licences,
summarised in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Each app carries the full
texts, opened from the **Licences** link at the bottom of its window.

This project is not affiliated with or endorsed by NASA or the Space Telescope Science
Institute.

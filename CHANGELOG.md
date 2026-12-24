# Changelog

Versions follow [Semantic Versioning](https://semver.org). Dates are year-month-day.

## 0.2.1 (2026-12-24)

- Fixed: with Overwrite ticked, two outputs whose names differ only in letter case
  (`M31.fits`, `m31.fits`) could silently replace one another on macOS and Windows.
- Fixed: a line break at the end of a metadata value became a `?` in the FITS header.
- Builds now install every package from a hash-pinned lock file, and the build steps are
  pinned to exact versions.
- Added unit tests, run on every build.
- The pipx instructions now install a tagged release, not the development branch.

## 0.2.0 (2026-12-24)

- FITS files now carry the sky coordinates (WCS), so converted images are plate solved:
  exact for mosaics, and a SIP fit checked against the original for single-detector images.
- FITS headers now include telescope, instrument, detector, filter, exposure time,
  observation dates, image centre, pixel scale, brightness unit, programme, product type
  and calibration software.
- The log line for each file says how the coordinates were written.
- The "Use the macOS file browser" option was removed.
- New build for Linux on ARM (`Linux-arm64`), for example Linux virtual machines on
  Apple Silicon Macs.
- The app can be installed with pip or pipx (`pyproject.toml`), which avoids the macOS
  and Windows security warnings shown for the downloaded apps.

## 0.1.0 (2026-12-24)

First versioned release.

- Converts the science array of Roman `.asdf` files to `.fits`, singly or in batches.
- Add files by button, by folder (searched with its subfolders) or by drag and drop.
- Rename outputs, choose one output folder, and optionally overwrite existing files.
- Falls back to the plain `asdf` library for files `roman_datamodels` cannot open.
- Command-line mode: `--convert` and `--version`.
- Builds for macOS (Apple Silicon and Intel), Windows and Linux, each carrying the
  licences of the software it includes.

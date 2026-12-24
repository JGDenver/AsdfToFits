# Changelog

Versions follow [Semantic Versioning](https://semver.org). Dates are year-month-day.

## Unreleased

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

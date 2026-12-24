"""ASDF to FITS: a small desktop app that converts Roman .asdf files to .fits.

Each FITS file holds the science image, with the sky coordinates (WCS) and the main
metadata (telescope, filter, exposure, dates, programme) in its header.

Run with no arguments for the window, or headless:

    asdf_to_fits.py --convert input.asdf output.fits [--overwrite]
    asdf_to_fits.py --version

--smoke-gui opens the window and closes it again straight away; build checks use it
to confirm that a packaged app can start.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

APP_NAME = "ASDF to FITS"
# Semantic versioning (MAJOR.MINOR.PATCH). This line is the single place the version is
# set: build.py reads it for the packaged apps, and a release is tagged v<version>.
__version__ = "0.2.1"
IS_MAC = sys.platform == "darwin"

# Shown as clickable links at the bottom of the window; they open in the default browser.
LINKS = [
    ("MAST Roman WFI search", "https://mast.stsci.edu/search/ui/#/roman_wfi/"),
    (
        "Roman commissioning datasets",
        "https://roman-docs.stsci.edu/roman-news-hub/roman-commissioning-datasets",
    ),
]


class OutputExists(Exception):
    pass


# Values Roman files use for "not filled in".
_PLACEHOLDERS = ("", "?", "N/A", "None", "none", "dummy value")


def _lookup(meta, path: str):
    """A value from the Roman metadata, such as "exposure.start_time", or None.

    Works on roman_datamodels objects and on the plain tree read with asdf alone.
    """
    node = meta
    for key in path.split("."):
        if node is None:
            return None
        try:
            node = node[key]
        except Exception:
            node = getattr(node, key, None)
    return node


def _first(meta, *paths):
    """The first of several metadata values that is actually filled in."""
    for path in paths:
        value = _lookup(meta, path)
        if value is None:
            continue
        if isinstance(value, str) and value.strip() in _PLACEHOLDERS:
            continue
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value <= -999999:
            continue
        return value
    return None


def _as_text(value) -> str | None:
    """Header text limited to what FITS allows: printable ASCII, 68 characters."""
    text = " ".join(str(value).split())  # line breaks and tabs become single spaces
    text = "".join(c if " " <= c <= "~" else "?" for c in text)
    return text[:68].strip() or None


def _as_date(value) -> str | None:
    """A UTC date and time in the FITS form, from an astropy Time or a string."""
    try:
        if getattr(value, "isscalar", True) is False:
            return None
        if hasattr(value, "utc"):
            return str(value.utc.isot)
        from astropy.time import Time

        return str(Time(str(value), scale="utc").isot)
    except Exception:
        return None


def _wcs_header(wcs, shape):
    """FITS coordinate (WCS) cards for a Roman coordinate object.

    Returns (header or None, short description for the log). Mosaics use a plain
    tangent-plane projection, which FITS stores exactly. Single-detector images include
    optical distortion, which is fitted with the SIP convention. Either way the result
    is checked against the original across the image before it is used.
    """
    import warnings

    import numpy as np
    from astropy.io import fits
    from astropy.wcs import WCS

    ny, nx = shape
    ys, xs = np.mgrid[0 : ny - 1 : 12j, 0 : nx - 1 : 12j]
    ra, dec = wcs(xs, ys)

    def error_in_pixels(header) -> float:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ra2, dec2 = WCS(header).all_pix2world(xs, ys, 0)
            scale = float(np.sqrt(abs(np.linalg.det(WCS(header).pixel_scale_matrix))))
        off = np.hypot((ra - ra2) * np.cos(np.deg2rad(dec)), dec - dec2)
        return float(np.nanmax(off) / scale)

    transform = wcs.forward_transform
    if (
        type(transform).__name__ == "FITSImagingWCSTransform"
        and type(getattr(transform, "projection", None)).__name__ == "Pix2Sky_Gnomonic"
    ):
        crpix = np.ravel(transform.crpix.value)
        crval = np.ravel(transform.crval.value)
        cdelt = np.ravel(transform.cdelt.value)
        cd = np.reshape(transform.pc.value, (2, 2)) * cdelt[:, None]
        header = fits.Header()
        header["WCSAXES"] = (2, "Number of coordinate axes")
        header["CTYPE1"] = ("RA---TAN", "Right ascension, gnomonic projection")
        header["CTYPE2"] = ("DEC--TAN", "Declination, gnomonic projection")
        header["CUNIT1"] = ("deg", "Units of CRVAL1 and the CD matrix")
        header["CUNIT2"] = ("deg", "Units of CRVAL2 and the CD matrix")
        header["CRPIX1"] = (float(crpix[0]) + 1, "Pixel coordinate of reference point")
        header["CRPIX2"] = (float(crpix[1]) + 1, "Pixel coordinate of reference point")
        header["CRVAL1"] = (float(crval[0]), "[deg] RA at reference point")
        header["CRVAL2"] = (float(crval[1]), "[deg] Dec at reference point")
        for i in (0, 1):
            for j in (0, 1):
                header[f"CD{i + 1}_{j + 1}"] = (float(cd[i, j]), "Coordinate transformation matrix")
        header["RADESYS"] = ("ICRS", "Equatorial coordinate system")
        if error_in_pixels(header) < 0.001:
            return header, "coordinates: exact"

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fitted = wcs.to_fits_sip(max_pix_error=0.01, max_inv_pix_error=0.01)
    header = fits.Header()
    for card in fitted.cards:
        if not card.keyword.startswith("NAXIS") and card.keyword not in ("MJDREF", "WCSNAME"):
            header.append(card)
    error = error_in_pixels(header)
    if error > 0.5:
        return None, f"coordinates left out: FITS form is off by {error:.1f} pixels"
    header["WCSFITER"] = (round(error, 6), "[pixel] Max error of this WCS vs Roman original")
    return header, f"coordinates: fitted to within {max(error, 0.001):.3f} pixel"


def fits_header(meta, shape, src: Path):
    """The FITS header for a converted file: sky coordinates and the main metadata.

    Returns (header, short description for the log). Never fails: anything missing or
    unreadable in the Roman file is left out of the header.
    """
    from astropy.io import fits

    header = fits.Header()
    notes = []

    def put(keyword: str, value, comment: str) -> None:
        if value is None:
            return
        if isinstance(value, str) and len(value) + len(comment) > 60:
            comment = ""  # a long value leaves no room for the comment
        try:
            header[keyword] = (value, comment)
        except Exception:
            pass

    def text(*paths):
        value = _first(meta, *paths)
        return None if value is None else _as_text(value)

    def number(*paths):
        value = _first(meta, *paths)
        try:
            return None if value is None else float(value)
        except Exception:
            return None

    put("TELESCOP", text("telescope"), "Telescope")
    put("INSTRUME", text("instrument.name"), "Instrument")
    put("DETECTOR", text("instrument.detector"), "Detector")
    put("FILTER", text("instrument.optical_element"), "Optical element")
    put(
        "EXPTIME",
        number("coadd_info.exposure_time", "exposure.effective_exposure_time", "exposure.exposure_time"),
        "[s] Exposure time",
    )
    start = _first(meta, "coadd_info.time_first", "exposure.start_time")
    end = _first(meta, "coadd_info.time_last", "exposure.end_time")
    middle = _first(meta, "coadd_info.time_mean")
    put("DATE-OBS", _as_date(start) if start is not None else None, "UTC start of observation")
    put("DATE-END", _as_date(end) if end is not None else None, "UTC end of observation")
    put("DATE-AVG", _as_date(middle) if middle is not None else None, "UTC midpoint of observation")
    if "DATE-OBS" in header:
        put("TIMESYS", "UTC", "Time scale of the dates")

    # Brightness unit, as defined by the Roman data format: mosaics are MJy/sr; single
    # images are MJy/sr once the pipeline's flux step has run, DN/s before that.
    model = text("model_type") or ""
    flux_step = text("cal_step.flux")
    if "Mosaic" in model or flux_step == "COMPLETE":
        put("BUNIT", "MJy/sr", "Brightness unit of the image")
    elif flux_step is not None and len(shape) == 2:
        put("BUNIT", "DN/s", "Brightness unit of the image")
        put("PHOTMJSR", number("photometry.conversion_megajanskys"), "[MJy/sr] Flux giving 1 DN/s")

    wcs = _lookup(meta, "wcs")
    if wcs is not None and len(shape) == 2:
        try:
            cards, note = _wcs_header(wcs, shape)
        except Exception as exc:
            cards, note = None, f"coordinates left out: {type(exc).__name__}"
        notes.append(note)
        if cards is not None:
            header.extend(cards, update=True)
            try:
                from astropy.wcs import WCS
                import numpy as np
                import warnings

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    solved = WCS(cards)
                    ra, dec = solved.all_pix2world((shape[1] - 1) / 2, (shape[0] - 1) / 2, 0)
                    scale = float(np.sqrt(abs(np.linalg.det(solved.pixel_scale_matrix)))) * 3600
                put("RA", round(float(ra), 8), "[deg] RA of image centre")
                put("DEC", round(float(dec), 8), "[deg] Dec of image centre")
                put("PIXSCALE", round(scale, 6), "[arcsec] Pixel size on the sky")
            except Exception:
                pass
    else:
        notes.append("no coordinates in this file")

    program = text("observation.program")
    put("PROGRAM", int(program) if program and program.isdigit() else program, "Roman programme number")
    put("TITLE", text("program.title"), "Programme title")
    put("PRODTYPE", text("product_type"), "Roman product type")
    put("SKYCELL", text("wcsinfo.skycell_name"), "Roman sky cell of this mosaic")
    put("ORIGIN", text("origin"), "Where the Roman file was made")
    put("CALSOFT", text("calibration_software_name"), "Calibration software")
    put("CALVER", text("calibration_software_version"), "Calibration software version")
    put("ORIGFILE", _as_text(src.name), "Roman file this was converted from")
    put("CREATOR", f"{APP_NAME} {__version__}", "Software that wrote this file")
    return header, "; ".join(notes)


def _write(data, header, dst: Path, overwrite: bool) -> tuple[int, ...]:
    import numpy as np
    from astropy.io import fits

    data = np.asarray(data)
    fits.PrimaryHDU(data=data, header=header).writeto(str(dst), overwrite=overwrite)
    return tuple(data.shape)


def convert(src: Path, dst: Path, overwrite: bool = False) -> tuple[tuple[int, ...], bool, str]:
    """Write the science array of a Roman ASDF file to a FITS file.

    The FITS header gets the sky coordinates and the main metadata (see fits_header).

    Opens the file with roman_datamodels. If that fails (for example Roman I-Sim
    products), falls back to the plain asdf library and reads roman -> data.

    Returns (shape of the array written, whether the fallback was used, a short note
    about the coordinates for the log).
    """
    # Imported here so the window appears before these heavy libraries load.
    import asdf
    import numpy as np
    import roman_datamodels as rdm

    if dst.exists() and not overwrite:
        raise OutputExists(str(dst))

    try:
        with rdm.open(str(src)) as model:
            data = np.asarray(model.data)
            header, note = fits_header(model.meta, data.shape, src)
    except Exception as first_error:
        try:
            with asdf.open(str(src)) as af:
                tree = af.tree
                roman = tree["roman"] if "roman" in tree else tree
                data = np.asarray(roman["data"])
                header, note = fits_header(_lookup(roman, "meta"), data.shape, src)
                return _write(data, header, dst, overwrite), True, note
        except Exception as second_error:
            raise RuntimeError(
                f"roman_datamodels could not open it ({type(first_error).__name__}: "
                f"{first_error}); the plain asdf fallback also failed "
                f"({type(second_error).__name__}: {second_error})"
            ) from second_error
    return _write(data, header, dst, overwrite), False, note


def find_asdf(folder: Path) -> list[Path]:
    """Every .asdf file in a folder and all of its subfolders, in a stable order."""
    import os

    found = []
    for root, dirs, names in os.walk(folder):
        dirs.sort()
        for name in sorted(names):
            if name.lower().endswith(".asdf") and not name.startswith("._"):
                found.append(Path(root) / name)
    return found


def default_name(src: Path) -> str:
    return src.stem + ".fits"


def clean_name(text: str, src: Path) -> str:
    """Turn what was typed in the Output name column into a safe file name."""
    name = Path(text.strip()).name
    if not name:
        return default_name(src)
    if Path(name).suffix.lower() not in (".fits", ".fit", ".fts"):
        name += ".fits"
    return name


def output_path(src: Path, out_dir: Path | None, name: str | None = None) -> Path:
    return (out_dir or src.parent) / (name or default_name(src))


def same_file(a: Path, b: Path) -> bool:
    """Whether two output paths name the same file.

    Comparing the names is not enough: macOS and Windows normally ignore letter case, so
    "M31.fits" and "m31.fits" are one file there, and a link can give a file two names.
    """
    import os

    if a == b:
        return True
    try:
        return a.exists() and b.exists() and os.path.samefile(a, b)
    except OSError:
        return False


def run_headless(argv: list[str]) -> int:
    args = [a for a in argv if a != "--overwrite"]
    if len(args) != 3:
        print("usage: --convert input.asdf output.fits [--overwrite]", file=sys.stderr)
        return 2
    try:
        shape, fallback, note = convert(Path(args[1]), Path(args[2]), overwrite="--overwrite" in argv)
    except OutputExists as exc:
        print(f"output already exists: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args[2]} shape={shape} [{note}]" + (" (plain asdf fallback)" if fallback else ""))
    return 0


def run_gui(smoke: bool = False) -> int:
    from PySide6.QtCore import QObject, Qt, QThread, QTimer, QUrl, Signal
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import (
        QApplication,
        QCheckBox,
        QFileDialog,
        QHBoxLayout,
        QLabel,
        QLineEdit,
        QAbstractItemView,
        QHeaderView,
        QTableWidget,
        QTableWidgetItem,
        QPlainTextEdit,
        QProgressBar,
        QPushButton,
        QVBoxLayout,
        QWidget,
    )

    class Worker(QObject):
        message = Signal(str)
        progress = Signal(int)
        finished = Signal(int, int, int)  # converted, skipped, failed

        def __init__(self, jobs: list[tuple[Path, Path]], overwrite: bool):
            super().__init__()
            self.jobs = jobs
            self.overwrite = overwrite
            self.cancelled = False

        def run(self) -> None:
            done = skipped = failed = 0
            self.message.emit("Loading Roman libraries…")
            written: list[Path] = []
            for i, (src, dst) in enumerate(self.jobs):
                if self.cancelled:
                    self.message.emit("Stopped.")
                    break
                try:
                    if any(same_file(dst, earlier) for earlier in written):
                        raise ValueError(f"another file in this batch is already saved as {dst}")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shape, fallback, note = convert(src, dst, self.overwrite)
                    written.append(dst)
                    dims = " × ".join(str(n) for n in shape)
                    extra = f"  [{note}]" if note else ""
                    extra += "  [read with plain asdf]" if fallback else ""
                    self.message.emit(f"✓ {src.name} → {dst.name}  ({dims}){extra}")
                    done += 1
                except OutputExists:
                    self.message.emit(f"– {src.name}: skipped, {dst.name} already exists")
                    skipped += 1
                except Exception as exc:  # report and carry on with the next file
                    self.message.emit(f"✗ {src.name}: {type(exc).__name__}: {exc}")
                    failed += 1
                self.progress.emit(i + 1)
            self.finished.emit(done, skipped, failed)

    class FileList(QTableWidget):
        dropped = Signal(list)

        def __init__(self):
            super().__init__(0, 2)
            self.setHorizontalHeaderLabels(["ASDF file", "Save as (double-click to rename)"])
            self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            self.verticalHeader().setVisible(False)
            self.setAcceptDrops(True)
            self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)

        def dragEnterEvent(self, event):
            if event.mimeData().hasUrls():
                event.acceptProposedAction()

        dragMoveEvent = dragEnterEvent

        def dropEvent(self, event):
            paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
            self.dropped.emit(paths)
            event.acceptProposedAction()

    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle(f"{APP_NAME} {__version__}")
            self.resize(640, 560)
            self.files: list[Path] = []
            self.last_dir = str(Path.home())
            self.thread: QThread | None = None
            self.worker: Worker | None = None

            layout = QVBoxLayout(self)

            layout.addWidget(
                QLabel(
                    "Drag .asdf files or folders here, or use Add Files / Add Folder. "
                    "Double-click a name in the Save as column to rename the output."
                )
            )
            self.list = FileList()
            self.list.dropped.connect(self.add_paths)
            layout.addWidget(self.list, 2)

            row = QHBoxLayout()
            self.add_btn = QPushButton("Add Files…")
            self.add_btn.clicked.connect(self.pick_files)
            self.add_folder_btn = QPushButton("Add Folder…")
            self.add_folder_btn.setToolTip("Find every .asdf file in a folder and its subfolders")
            self.add_folder_btn.clicked.connect(self.pick_folder)
            self.remove_btn = QPushButton("Remove Selected")
            self.remove_btn.clicked.connect(self.remove_selected)
            self.clear_btn = QPushButton("Clear")
            self.clear_btn.clicked.connect(self.clear_files)
            row.addWidget(self.add_btn)
            row.addWidget(self.add_folder_btn)
            row.addWidget(self.remove_btn)
            row.addWidget(self.clear_btn)
            row.addStretch(1)
            layout.addLayout(row)

            row = QHBoxLayout()
            row.addWidget(QLabel("Save to:"))
            self.out_edit = QLineEdit()
            self.out_edit.setReadOnly(True)
            self.out_edit.setPlaceholderText("Same folder as each .asdf file")
            row.addWidget(self.out_edit, 1)
            self.out_btn = QPushButton("Choose…")
            self.out_btn.clicked.connect(self.pick_out_dir)
            self.out_reset_btn = QPushButton("Reset")
            self.out_reset_btn.clicked.connect(self.out_edit.clear)
            row.addWidget(self.out_btn)
            row.addWidget(self.out_reset_btn)
            layout.addLayout(row)

            self.overwrite_box = QCheckBox("Overwrite existing .fits files")
            layout.addWidget(self.overwrite_box)

            row = QHBoxLayout()
            self.progress = QProgressBar()
            self.progress.setValue(0)
            row.addWidget(self.progress, 1)
            self.convert_btn = QPushButton("Convert")
            self.convert_btn.setDefault(True)
            self.convert_btn.clicked.connect(self.start_or_stop)
            row.addWidget(self.convert_btn)
            layout.addLayout(row)

            self.log = QPlainTextEdit()
            self.log.setReadOnly(True)
            layout.addWidget(self.log, 2)

            text = "Get Roman data:  " + "  ·  ".join(
                f'<a href="{url}">{title}</a>' for title, url in LINKS
            )
            # Packaged builds carry the licences of the software they include.
            notices = Path(__file__).resolve().parent / "THIRD_PARTY_LICENSES.txt"
            if notices.exists():
                href = QUrl.fromLocalFile(str(notices)).toString()
                text += f'  ·  <a href="{href}">Licences</a>'
            links = QLabel(text)
            links.setTextFormat(Qt.TextFormat.RichText)
            links.setOpenExternalLinks(True)
            for title, url in LINKS:
                links.setToolTip(links.toolTip() + url + "\n")
            links.setToolTip(links.toolTip().strip())
            layout.addWidget(links)

            self.refresh()

        # --- file list -------------------------------------------------
        def add_paths(self, paths: list[Path]) -> None:
            for p in paths:
                is_dir = p.is_dir()
                found = find_asdf(p) if is_dir else [p]
                added = 0
                for f in found:
                    if f.suffix.lower() == ".asdf" and f not in self.files:
                        added += 1
                        self.files.append(f)
                        row = self.list.rowCount()
                        self.list.insertRow(row)
                        source = QTableWidgetItem(f.name)
                        source.setToolTip(str(f))
                        source.setFlags(source.flags() & ~Qt.ItemFlag.ItemIsEditable)
                        self.list.setItem(row, 0, source)
                        self.list.setItem(row, 1, QTableWidgetItem(default_name(f)))
                if is_dir:
                    already = len(found) - added
                    extra = f" ({already} already in the list)" if already else ""
                    self.log.appendPlainText(
                        f"Found {len(found)} .asdf file(s) in {p}, including subfolders{extra}."
                    )
            self.refresh()

        def pick_files(self) -> None:
            names, _ = QFileDialog.getOpenFileNames(
                self,
                "Choose ASDF files",
                self.last_dir,
                "ASDF files (*.asdf);;All files (*)",
            )
            if names:
                self.last_dir = str(Path(names[0]).parent)
            self.add_paths([Path(n) for n in names])

        def pick_folder(self) -> None:
            name = QFileDialog.getExistingDirectory(
                self,
                "Choose a folder to search for ASDF files",
                self.last_dir,
                QFileDialog.Option.ShowDirsOnly,
            )
            if name:
                self.last_dir = name
                self.add_paths([Path(name)])

        def remove_selected(self) -> None:
            rows = sorted({i.row() for i in self.list.selectedIndexes()}, reverse=True)
            for row in rows:
                self.list.removeRow(row)
                del self.files[row]
            self.refresh()

        def clear_files(self) -> None:
            self.files.clear()
            self.list.setRowCount(0)
            self.refresh()

        def pick_out_dir(self) -> None:
            name = QFileDialog.getExistingDirectory(
                self,
                "Choose output folder",
                self.last_dir,
                QFileDialog.Option.ShowDirsOnly,
            )
            if name:
                self.out_edit.setText(name)

        def refresh(self) -> None:
            busy = self.thread is not None
            for w in (
                self.add_btn,
                self.add_folder_btn,
                self.remove_btn,
                self.clear_btn,
                self.out_btn,
                self.out_reset_btn,
                self.overwrite_box,
            ):
                w.setEnabled(not busy)
            self.list.setAcceptDrops(not busy)
            self.list.setEditTriggers(
                QAbstractItemView.EditTrigger.NoEditTriggers
                if busy
                else QAbstractItemView.EditTrigger.DoubleClicked
                | QAbstractItemView.EditTrigger.EditKeyPressed
            )
            self.convert_btn.setText("Stop" if busy else "Convert")
            self.convert_btn.setEnabled(busy or bool(self.files))

        # --- conversion ------------------------------------------------
        def start_or_stop(self) -> None:
            if self.worker is not None:
                self.worker.cancelled = True
                self.convert_btn.setEnabled(False)
                return
            out_dir = Path(self.out_edit.text()) if self.out_edit.text() else None
            self.progress.setMaximum(len(self.files))
            self.progress.setValue(0)
            self.thread = QThread(self)
            jobs = []
            for row, src in enumerate(self.files):
                name = clean_name(self.list.item(row, 1).text(), src)
                self.list.item(row, 1).setText(name)
                jobs.append((src, output_path(src, out_dir, name)))
            self.worker = Worker(jobs, self.overwrite_box.isChecked())
            self.worker.moveToThread(self.thread)
            self.thread.started.connect(self.worker.run)
            self.worker.message.connect(self.log.appendPlainText)
            self.worker.progress.connect(self.progress.setValue)
            self.worker.finished.connect(self.on_finished)
            self.thread.start()
            self.refresh()

        def on_finished(self, done: int, skipped: int, failed: int) -> None:
            self.log.appendPlainText(
                f"Done: {done} converted, {skipped} skipped, {failed} failed.\n"
            )
            self.thread.quit()
            self.thread.wait()
            self.thread = None
            self.worker = None
            self.refresh()

        def closeEvent(self, event):
            if self.worker is not None:
                self.worker.cancelled = True
                self.thread.quit()
                self.thread.wait()
            event.accept()

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    # Title-bar and taskbar icon. On macOS the icon comes from the app bundle instead.
    icon = Path(__file__).resolve().parent / "icon.png"
    if not IS_MAC and icon.exists():
        app.setWindowIcon(QIcon(str(icon)))
    window = Window()
    window.add_paths([Path(a) for a in sys.argv[1:] if not a.startswith("-")])
    window.show()
    if smoke:
        QTimer.singleShot(500, app.quit)
    return app.exec()


def main() -> int:
    if "--version" in sys.argv[1:]:
        print(f"{APP_NAME} {__version__}")
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "--convert":
        try:
            return run_headless(sys.argv[1:])
        except Exception:
            traceback.print_exc()
            return 1
    return run_gui(smoke="--smoke-gui" in sys.argv)


if __name__ == "__main__":
    sys.exit(main())

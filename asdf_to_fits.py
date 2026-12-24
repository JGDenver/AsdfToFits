"""ASDF to FITS: a small desktop app that converts Roman .asdf files to .fits.

The conversion is the one from the guide:

    with rdm.open(src) as model:
        hdu = fits.PrimaryHDU(data=model.data)
        hdu.writeto(dst, overwrite=False)

Run with no arguments for the window, or headless:

    asdf_to_fits.py --convert input.asdf output.fits [--overwrite]

--smoke-gui opens the window and closes it again straight away; build checks use it
to confirm that a packaged app can start.
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path

APP_NAME = "ASDF to FITS"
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


def _write(data, dst: Path, overwrite: bool) -> tuple[int, ...]:
    import numpy as np
    from astropy.io import fits

    data = np.asarray(data)
    fits.PrimaryHDU(data=data).writeto(str(dst), overwrite=overwrite)
    return tuple(data.shape)


def convert(src: Path, dst: Path, overwrite: bool = False) -> tuple[tuple[int, ...], bool]:
    """Write the science array of a Roman ASDF file to a FITS file.

    Opens the file with roman_datamodels. If that fails (for example Roman I-Sim
    products), falls back to the plain asdf library and reads roman -> data.

    Returns (shape of the array written, whether the fallback was used).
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
    except Exception as first_error:
        try:
            with asdf.open(str(src)) as af:
                tree = af.tree
                roman = tree["roman"] if "roman" in tree else tree
                return _write(roman["data"], dst, overwrite), True
        except Exception as second_error:
            raise RuntimeError(
                f"roman_datamodels could not open it ({type(first_error).__name__}: "
                f"{first_error}); the plain asdf fallback also failed "
                f"({type(second_error).__name__}: {second_error})"
            ) from second_error
    return _write(data, dst, overwrite), False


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


def run_headless(argv: list[str]) -> int:
    args = [a for a in argv if a != "--overwrite"]
    if len(args) != 3:
        print("usage: --convert input.asdf output.fits [--overwrite]", file=sys.stderr)
        return 2
    try:
        shape, fallback = convert(Path(args[1]), Path(args[2]), overwrite="--overwrite" in argv)
    except OutputExists as exc:
        print(f"output already exists: {exc}", file=sys.stderr)
        return 1
    print(f"wrote {args[2]} shape={shape}" + (" (plain asdf fallback)" if fallback else ""))
    return 0


def run_gui(smoke: bool = False) -> int:
    from PySide6.QtCore import QObject, QSettings, Qt, QThread, QTimer, QUrl, Signal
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
            written: set[Path] = set()
            for i, (src, dst) in enumerate(self.jobs):
                if self.cancelled:
                    self.message.emit("Stopped.")
                    break
                try:
                    if dst in written:
                        raise ValueError(f"another file in this batch is already saved as {dst}")
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shape, fallback = convert(src, dst, self.overwrite)
                    written.add(dst)
                    dims = " × ".join(str(n) for n in shape)
                    note = "  [read with plain asdf]" if fallback else ""
                    self.message.emit(f"✓ {src.name} → {dst.name}  ({dims}){note}")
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
            self.setWindowTitle(APP_NAME)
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

            # The macOS file browser runs in a separate system service, which froze the app
            # once when Finder and iCloud were stuck. Unticking this uses the app's own
            # built-in chooser instead. The choice is remembered between launches.
            # Windows and Linux always use the system file browser, so the box is hidden there.
            self.settings = QSettings("local", "AsdfToFits")
            self.native_box = QCheckBox("Use the macOS file browser (untick if Add Files freezes)")
            self.native_box.setChecked(self.settings.value("native_dialogs", True, type=bool))
            self.native_box.toggled.connect(
                lambda on: (self.settings.setValue("native_dialogs", on), self.settings.sync())
            )
            layout.addWidget(self.native_box)
            if not IS_MAC:
                self.native_box.hide()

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

        def dialog_options(self):
            if not IS_MAC or self.native_box.isChecked():
                return QFileDialog.Option(0)
            return QFileDialog.Option.DontUseNativeDialog

        def pick_files(self) -> None:
            names, _ = QFileDialog.getOpenFileNames(
                self,
                "Choose ASDF files",
                self.last_dir,
                "ASDF files (*.asdf);;All files (*)",
                options=self.dialog_options(),
            )
            if names:
                self.last_dir = str(Path(names[0]).parent)
            self.add_paths([Path(n) for n in names])

        def pick_folder(self) -> None:
            name = QFileDialog.getExistingDirectory(
                self,
                "Choose a folder to search for ASDF files",
                self.last_dir,
                QFileDialog.Option.ShowDirsOnly | self.dialog_options(),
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
                QFileDialog.Option.ShowDirsOnly | self.dialog_options(),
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
                self.native_box,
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
    if len(sys.argv) > 1 and sys.argv[1] == "--convert":
        try:
            return run_headless(sys.argv[1:])
        except Exception:
            traceback.print_exc()
            return 1
    return run_gui(smoke="--smoke-gui" in sys.argv)


if __name__ == "__main__":
    sys.exit(main())

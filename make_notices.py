"""Writes THIRD_PARTY_LICENSES.txt: the licence texts of everything packaged with the app.

    python make_notices.py

build.py runs this before every build, so the file always matches the packages that are
actually installed on the system doing the build. It is generated, not committed.
The human-readable summary is THIRD_PARTY_NOTICES.md.
"""

import os
import sys
import sysconfig
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "THIRD_PARTY_LICENSES.txt"
RULE = "=" * 78
LICENCE_FILE_WORDS = ("LICEN", "COPYING", "NOTICE", "AUTHORS")

HEADER = """\
ASDF to FITS: third-party software

ASDF to FITS itself is under the BSD 3-Clause licence (see LICENSE).

This app is packaged together with the third-party software listed below. Each
part stays under its own licence, reproduced in this file. The list is made from
the packages installed on the system that built this copy of the app, so it also
covers a few tools used only to build it.

Qt and PySide6 (LGPL-3.0)
    The window is drawn with Qt, through PySide6 (Qt for Python), both from
    The Qt Company Ltd and other contributors. They are used here under the GNU
    Lesser General Public License version 3. Both LGPL-3.0 and the GPL-3.0 it
    builds on are reproduced in full below.
    Qt and PySide6 are included unmodified, as separate library files inside the
    app's folder (the PySide6 and shiboken6 folders and the Qt libraries beside
    them). You may replace them with your own compatible builds, and you may
    reverse engineer this app to debug such changes.
    Source code:  https://download.qt.io/official_releases/qt/
                  https://download.qt.io/official_releases/QtForPython/
    Licences of the third-party code inside Qt itself:
                  https://doc.qt.io/qt-6/licenses-used-in-qt.html

PyInstaller
    The app is packaged with PyInstaller, whose start-up program (the
    "bootloader") is part of the app. PyInstaller is GPL-2.0-or-later with a
    special exception that allows packaged programs to be distributed under any
    licence. Its licence is below under "pyinstaller".
"""


def licence_name(meta) -> str:
    name = meta.get("License-Expression")
    if not name:
        classifiers = [
            c.split("::")[-1].strip()
            for c in meta.get_all("Classifier") or []
            if c.startswith("License ::")
        ]
        first_line = (meta.get("License") or "").strip().splitlines()[:1]
        name = ", ".join(classifiers) or (first_line[0][:80] if first_line else "")
    return name or "see the licence text below"


def homepage(meta) -> str:
    if meta.get("Home-page"):
        return meta["Home-page"]
    for entry in meta.get_all("Project-URL") or []:
        label, _, url = entry.partition(",")
        if label.strip().lower() in ("homepage", "home", "repository", "source", "source code"):
            return url.strip()
    return ""


def licence_texts(dist) -> list[tuple[str, str]]:
    texts = []
    for f in dist.files or []:
        if ".dist-info" not in str(f) or not any(w in f.name.upper() for w in LICENCE_FILE_WORDS):
            continue
        path = Path(dist.locate_file(f))
        if path.is_file():
            texts.append((f.name, path.read_text(encoding="utf-8", errors="replace").strip()))
    return texts


def python_licence() -> str:
    for path in (
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE.txt",
        Path(sys.base_prefix) / "LICENSE",
    ):
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="replace").strip()
    return "Python Software Foundation License Version 2: https://docs.python.org/3/license.html"


def main() -> int:
    parts = [HEADER]

    def section(title: str, body: str) -> None:
        parts.append(f"{RULE}\n{title}\n{RULE}\n\n{body}\n")

    version = ".".join(str(n) for n in sys.version_info[:3])
    section(f"Python {version}\nhttps://www.python.org", python_licence())

    dists = {d.metadata["Name"].lower(): d for d in metadata.distributions() if d.metadata["Name"]}
    for key in sorted(dists):
        dist, meta = dists[key], dists[key].metadata
        title = f"{meta['Name']} {dist.version}\nLicence: {licence_name(meta)}"
        if homepage(meta):
            title += f"\n{homepage(meta)}"
        texts = licence_texts(dist)
        if key in ("pyside6-essentials", "pyside6_essentials", "shiboken6", "pyside6", "pyside6-addons"):
            body = "Used under LGPL-3.0. See the note at the top of this file and the\nLGPL-3.0 and GPL-3.0 texts at the end."
        elif texts:
            body = "\n\n".join(f"--- {name} ---\n\n{text}" for name, text in texts)
        else:
            body = "No licence file is included in this package; see its home page."
        section(title, body)

    for name in ("LGPL-3.0", "GPL-3.0"):
        text = (HERE / "licenses" / f"{name}.txt").read_text(encoding="utf-8").strip()
        section(f"{name} (applies to Qt and PySide6)", text)

    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT.name}: {len(dists)} packages, {OUT.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())

# Third-party software

ASDF to FITS is under the BSD 3-Clause licence (see `LICENSE`). That licence covers this
project's own code, icon and sample files only.

The source code in this repository contains no third-party code. The **packaged apps**
(the macOS, Windows and Linux builds) do: each one includes Python and the libraries
below, and each library stays under its own licence.

Every packaged app carries the full licence texts in a file named
`THIRD_PARTY_LICENSES.txt`, opened from the **Licences** link at the bottom of the app's
window. `make_notices.py` generates that file during the build from the packages actually
installed, so it always matches the build it ships in. The table below is a summary.

| Software | Used for | Licence |
|---|---|---|
| Python | Runs the app | PSF-2.0 |
| Qt, PySide6, shiboken6 | The window | LGPL-3.0 (see below) |
| roman_datamodels, rad | Reading Roman files | BSD-3-Clause |
| asdf, asdf-astropy, asdf_standard, asdf_transform_schemas, asdf_coordinates_schemas, asdf_wcs_schemas | Reading ASDF files | BSD-3-Clause |
| gwcs | Needed by roman_datamodels | BSD-3-Clause |
| astropy, astropy-iers-data, pyerfa | Writing FITS files | BSD-3-Clause |
| numpy | Arrays | BSD-3-Clause, with bundled parts under 0BSD, MIT, Zlib and CC0-1.0 |
| scipy | Needed by gwcs | BSD-3-Clause |
| pyarrow | Needed by roman_datamodels | Apache-2.0 |
| lz4 | Needed by roman_datamodels | BSD-3-Clause |
| semantic-version | Needed by asdf and roman_datamodels | BSD-2-Clause |
| packaging | Needed by asdf and astropy | Apache-2.0 or BSD-2-Clause |
| attrs, jmespath, PyYAML | Needed by asdf (PyYAML also by astropy) | MIT |
| typing_extensions | Needed by asdf | PSF-2.0 |
| PyInstaller (start-up program only) | Packaging | GPL-2.0-or-later with an exception allowing packaged apps under any licence |

The exact set and versions can differ a little between systems; the file inside each app
is the authoritative list for that app.

## Qt and PySide6 (LGPL-3.0)

Qt and PySide6 (Qt for Python) are used under the GNU Lesser General Public License
version 3. The texts are in `licenses/LGPL-3.0.txt` and `licenses/GPL-3.0.txt`.

- They are included unmodified, as separate library files inside the app's folder, and can
  be replaced with other compatible builds.
- Source code: <https://download.qt.io/official_releases/qt/> and
  <https://download.qt.io/official_releases/QtForPython/>
- Licences of the third-party code inside Qt: <https://doc.qt.io/qt-6/licenses-used-in-qt.html>

## Roman data

The files in `samples/` are synthetic test files generated for this project. They are not
telescope data.

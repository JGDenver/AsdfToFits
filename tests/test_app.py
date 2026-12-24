"""Unit tests for the conversion code (not the window).

    python -m unittest discover -s tests -v

They use only Python's built-in unittest, on purpose: with pytest installed in the build
environment, PyInstaller's astropy support fails. They read the small synthetic files in
samples/. The packaged apps are checked separately by smoke_test.py.
"""

import contextlib
import io
import sys
import tempfile
import unittest
import warnings
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import asdf_to_fits as app  # noqa: E402

SAMPLES = ROOT / "samples"


class TempDirCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)


def _sky_error_in_pixels(header, wcs, shape):
    from astropy.wcs import WCS

    ys, xs = np.mgrid[0 : shape[0] - 1 : 9j, 0 : shape[1] - 1 : 9j]
    ra, dec = wcs(xs, ys)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        px, py = WCS(header).all_world2pix(ra, dec, 0)
    return float(np.max(np.hypot(px - xs, py - ys)))


def _distorted_wcs(size):
    """A coordinate object with optical distortion, like a single-detector Roman image."""
    import astropy.coordinates as coord
    import astropy.units as u
    from astropy.modeling import models
    from gwcs import WCS, coordinate_frames as cf

    half = size / 2
    centre = models.Shift(-half) & models.Shift(-half)
    px = models.Polynomial2D(3, c0_0=0, c1_0=1, c0_1=0, c2_0=2e-6, c1_1=-1e-6, c0_2=3e-6, c3_0=4e-10)
    py = models.Polynomial2D(3, c0_0=0, c1_0=0, c0_1=1, c2_0=-1e-6, c1_1=2e-6, c0_2=1e-6, c0_3=-3e-10)
    distort = models.Mapping((0, 1, 0, 1)) | px & py
    scale = models.Scale(-0.11 / 3600) & models.Scale(0.11 / 3600)
    sky = models.Pix2Sky_TAN() | models.RotateNative2Celestial(159.1, -58.7, 180.0)
    detector = cf.Frame2D(name="detector", axes_order=(0, 1), unit=(u.pix, u.pix))
    world = cf.CelestialFrame(reference_frame=coord.ICRS(), name="world", unit=(u.deg, u.deg))
    wcs = WCS([(detector, centre | distort | scale | sky), (world, None)])
    wcs.bounding_box = ((-0.5, size - 0.5), (-0.5, size - 0.5))
    return wcs


class FileNames(TempDirCase):
    def test_default_name(self):
        self.assertEqual(app.default_name(Path("/data/r01_f062_coadd.asdf")), "r01_f062_coadd.fits")

    def test_clean_name(self):
        cases = [
            ("", "image.fits"),
            ("   ", "image.fits"),
            ("m31", "m31.fits"),
            ("m31.fits", "m31.fits"),
            ("m31.FIT", "m31.FIT"),
            ("m31.fts", "m31.fts"),
            ("  m31.fits  ", "m31.fits"),
            ("m31.v2", "m31.v2.fits"),
            ("../../elsewhere/m31", "m31.fits"),
            ("/tmp/m31.fits", "m31.fits"),
        ]
        for typed, expected in cases:
            with self.subTest(typed=typed):
                self.assertEqual(app.clean_name(typed, Path("/data/image.asdf")), expected)

    def test_output_path(self):
        src = Path("/data/in/image.asdf")
        self.assertEqual(app.output_path(src, None), Path("/data/in/image.fits"))
        self.assertEqual(app.output_path(src, Path("/out")), Path("/out/image.fits"))
        self.assertEqual(app.output_path(src, Path("/out"), "m31.fits"), Path("/out/m31.fits"))

    def test_find_asdf(self):
        (self.tmp / "b").mkdir()
        (self.tmp / "a" / "deep").mkdir(parents=True)
        for name in ("z.asdf", "a/one.ASDF", "a/deep/two.asdf", "b/three.asdf",
                     "a/._hidden.asdf", "a/notes.txt", "b/image.fits"):
            (self.tmp / name).write_bytes(b"")
        found = [p.relative_to(self.tmp).as_posix() for p in app.find_asdf(self.tmp)]
        self.assertEqual(found, ["z.asdf", "a/one.ASDF", "a/deep/two.asdf", "b/three.asdf"])

    def test_same_file(self):
        upper, lower, other = self.tmp / "M31.fits", self.tmp / "m31.fits", self.tmp / "m32.fits"
        self.assertTrue(app.same_file(upper, upper))
        # Neither exists yet, so only the names can be compared. Windows paths compare
        # equal regardless of letter case; macOS and Linux paths do not.
        self.assertEqual(app.same_file(upper, lower), upper == lower)
        upper.write_bytes(b"x")
        # Where the file system ignores letter case these are one file; elsewhere, two.
        self.assertEqual(app.same_file(upper, lower), lower.exists())
        other.write_bytes(b"y")
        self.assertFalse(app.same_file(upper, other))


class HeaderHelpers(unittest.TestCase):
    def test_first_skips_placeholders(self):
        meta = {"a": "?", "b": -999999.0, "c": "", "d": {"e": "F062"}, "f": None, "g": 0, "h": False}
        self.assertEqual(app._first(meta, "a", "b", "c", "f", "missing.key", "d.e"), "F062")
        self.assertEqual(app._first(meta, "g"), 0)
        self.assertIs(app._first(meta, "h"), False)
        self.assertIsNone(app._first(meta, "a", "b"))
        self.assertIsNone(app._first(None, "a"))

    def test_as_text_is_fits_safe(self):
        self.assertEqual(app._as_text("  Mosaics \u2013 d\u00e9j\u00e0 vu\n"), "Mosaics ? d?j? vu")
        self.assertEqual(app._as_text("two\nlines\tand a tab"), "two lines and a tab")
        self.assertEqual(len(app._as_text("x" * 200)), 68)
        self.assertIsNone(app._as_text("   "))

    def test_as_date(self):
        from astropy.time import Time

        stamp = "2026-10-23T06:38:02.175"
        self.assertEqual(app._as_date(Time(stamp, scale="utc")), stamp)
        self.assertEqual(app._as_date("2026-10-23 06:38:02.175"), stamp)
        self.assertIsNone(app._as_date("not a date"))
        self.assertIsNone(app._as_date(Time(["2026-10-23T06:00:00", "2026-10-23T07:00:00"])))

    def test_header_with_nothing_to_read(self):
        header, note = app.fits_header(None, (8, 8), Path("x.asdf"))
        self.assertEqual(header["ORIGFILE"], "x.asdf")
        self.assertEqual(header["CREATOR"], f"{app.APP_NAME} {app.__version__}")
        self.assertNotIn("CTYPE1", header)
        self.assertNotIn("TELESCOP", header)
        self.assertEqual(note, "no coordinates in this file")

    def test_header_survives_broken_metadata(self):
        class Broken:
            forward_transform = None

            def __call__(self, *args):
                raise RuntimeError("no transform")

        meta = {"telescope": "ROMAN", "wcs": Broken(), "exposure": {"start_time": object()}}
        header, note = app.fits_header(meta, (8, 8), Path("x.asdf"))
        self.assertEqual(header["TELESCOP"], "ROMAN")
        self.assertNotIn("CTYPE1", header)
        self.assertTrue(note.startswith("coordinates left out"))

    def test_units(self):
        def unit(meta):
            return app.fits_header(meta, (8, 8), Path("x.asdf"))[0].get("BUNIT")

        self.assertEqual(unit({"model_type": "MosaicModel"}), "MJy/sr")
        self.assertEqual(unit({"model_type": "ImageModel", "cal_step": {"flux": "COMPLETE"}}), "MJy/sr")
        self.assertEqual(unit({"model_type": "ImageModel", "cal_step": {"flux": "INCOMPLETE"}}), "DN/s")
        self.assertIsNone(unit({"model_type": "ImageModel"}))
        header, _ = app.fits_header(
            {"cal_step": {"flux": "SKIPPED"}, "photometry": {"conversion_megajanskys": 0.48}},
            (8, 8), Path("x.asdf"),
        )
        self.assertEqual(header["PHOTMJSR"], 0.48)


class Coordinates(unittest.TestCase):
    def test_mosaic_coordinates_are_exact(self):
        import asdf

        with asdf.open(SAMPLES / "fake_mosaic.asdf") as af:
            wcs = af.tree["roman"]["meta"]["wcs"]
            header, note = app._wcs_header(wcs, (64, 64))
            self.assertEqual(note, "coordinates: exact")
            self.assertEqual((header["CTYPE1"], header["CTYPE2"]), ("RA---TAN", "DEC--TAN"))
            self.assertNotIn("A_ORDER", header)
            self.assertLess(_sky_error_in_pixels(header, wcs, (64, 64)), 1e-6)

    def test_distorted_coordinates_are_fitted(self):
        size = 2000
        wcs = _distorted_wcs(size)
        header, note = app._wcs_header(wcs, (size, size))
        self.assertTrue(note.startswith("coordinates: fitted to within"))
        self.assertEqual(header["CTYPE1"], "RA---TAN-SIP")
        self.assertLess(header["WCSFITER"], 0.01)
        self.assertLess(_sky_error_in_pixels(header, wcs, (size, size)), 0.02)
        # Without the fit, a plain projection is off by pixels: the distortion is real.
        plain = header.copy()
        for key in [k for k in plain if k[:2] in ("A_", "B_") or k[:3] in ("AP_", "BP_")]:
            del plain[key]
        plain["CTYPE1"], plain["CTYPE2"] = "RA---TAN", "DEC--TAN"
        self.assertGreater(_sky_error_in_pixels(plain, wcs, (size, size)), 1.0)


class Conversions(TempDirCase):
    def test_convert_samples(self):
        import asdf
        from astropy.io import fits

        cases = [
            ("fake_image", (64, 64), False, None),
            ("fake_ramp", (4, 32, 32), False, "no coordinates in this file"),
            ("plain_roman", (48, 48), True, "no coordinates in this file"),
            ("fake_mosaic", (64, 64), True, "coordinates: exact"),
        ]
        for name, shape, fallback, note in cases:
            with self.subTest(sample=name):
                src, dst = SAMPLES / f"{name}.asdf", self.tmp / f"{name}.fits"
                got_shape, got_fallback, got_note = app.convert(src, dst)
                self.assertEqual(got_shape, shape)
                self.assertIs(got_fallback, fallback)
                if note is not None:
                    self.assertEqual(got_note, note)
                with asdf.open(src) as af:
                    expected = np.asarray(af.tree["roman"]["data"])
                written = fits.getdata(dst, memmap=False)
                self.assertEqual(written.dtype.newbyteorder("="), expected.dtype.newbyteorder("="))
                self.assertTrue(np.array_equal(written, expected))
                self.assertEqual(fits.getheader(dst)["ORIGFILE"], f"{name}.asdf")

    def test_mosaic_header(self):
        from astropy.io import fits

        dst = self.tmp / "out.fits"
        app.convert(SAMPLES / "fake_mosaic.asdf", dst)
        header = fits.getheader(dst)
        expected = {
            "TELESCOP": "ROMAN", "INSTRUME": "WFI", "FILTER": "F062", "EXPTIME": 1200.0,
            "DATE-OBS": "2026-10-23T06:00:00.000", "DATE-END": "2026-10-23T06:30:00.000",
            "DATE-AVG": "2026-10-23T06:15:00.000", "TIMESYS": "UTC", "BUNIT": "MJy/sr",
            "CRVAL1": 160.0, "CRVAL2": -57.2, "CRPIX1": -99.5, "CRPIX2": 201.5,
            "PIXSCALE": 0.055, "PROGRAM": 99999, "PRODTYPE": "p_visit_coadd", "SKYCELL": "sample",
            "TITLE": "Synthetic sample, not telescope data", "RADESYS": "ICRS",
        }
        for key, value in expected.items():
            with self.subTest(key=key):
                if isinstance(value, float):
                    self.assertAlmostEqual(header[key], value, places=9)
                else:
                    self.assertEqual(header[key], value)
        self.assertNotIn("DETECTOR", header)  # a mosaic has no single detector
        self.assertNotIn("CALSOFT", header)  # "none" is a placeholder, not a value

    def test_existing_output_is_kept(self):
        dst = self.tmp / "out.fits"
        dst.write_bytes(b"precious")
        with self.assertRaises(app.OutputExists):
            app.convert(SAMPLES / "fake_image.asdf", dst)
        self.assertEqual(dst.read_bytes(), b"precious")
        app.convert(SAMPLES / "fake_image.asdf", dst, overwrite=True)
        self.assertGreater(dst.stat().st_size, 2880)

    def test_unreadable_file_reports_both_readers(self):
        bad = self.tmp / "bad.asdf"
        bad.write_bytes(b"this is not an ASDF file")
        with self.assertRaisesRegex(RuntimeError, "plain asdf fallback also failed"):
            app.convert(bad, self.tmp / "bad.fits")
        self.assertFalse((self.tmp / "bad.fits").exists())

    def test_headless(self):
        dst = self.tmp / "out.fits"
        args = ["--convert", str(SAMPLES / "fake_mosaic.asdf"), str(dst)]
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(app.run_headless(args), 0)
            self.assertEqual(app.run_headless(args), 1)  # already exists
            self.assertEqual(app.run_headless(args + ["--overwrite"]), 0)
            self.assertEqual(app.run_headless(["--convert", "only-one-argument"]), 2)
        self.assertIn("coordinates: exact", out.getvalue())
        self.assertIn("already exists", err.getvalue())


if __name__ == "__main__":
    unittest.main()

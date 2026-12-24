"""Unit tests for the conversion code (not the window).

    python -m pytest

They use the small synthetic files in samples/. The packaged apps are checked
separately by smoke_test.py.
"""

import sys
import warnings
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import asdf_to_fits as app  # noqa: E402

SAMPLES = ROOT / "samples"


# --- file names -----------------------------------------------------------------------


def test_default_name():
    assert app.default_name(Path("/data/r01_f062_coadd.asdf")) == "r01_f062_coadd.fits"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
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
    ],
)
def test_clean_name(typed, expected):
    assert app.clean_name(typed, Path("/data/image.asdf")) == expected


def test_output_path():
    src = Path("/data/in/image.asdf")
    assert app.output_path(src, None) == Path("/data/in/image.fits")
    assert app.output_path(src, Path("/out")) == Path("/out/image.fits")
    assert app.output_path(src, Path("/out"), "m31.fits") == Path("/out/m31.fits")


def test_find_asdf(tmp_path):
    (tmp_path / "b").mkdir()
    (tmp_path / "a" / "deep").mkdir(parents=True)
    for name in ("z.asdf", "a/one.ASDF", "a/deep/two.asdf", "b/three.asdf",
                 "a/._hidden.asdf", "a/notes.txt", "b/image.fits"):
        (tmp_path / name).write_bytes(b"")
    found = [p.relative_to(tmp_path).as_posix() for p in app.find_asdf(tmp_path)]
    assert found == ["z.asdf", "a/one.ASDF", "a/deep/two.asdf", "b/three.asdf"]


def test_same_file(tmp_path):
    upper, lower, other = tmp_path / "M31.fits", tmp_path / "m31.fits", tmp_path / "m32.fits"
    assert app.same_file(upper, upper)
    assert not app.same_file(upper, lower)  # neither exists yet
    upper.write_bytes(b"x")
    # Where the file system ignores letter case these are one file; elsewhere they are two.
    assert app.same_file(upper, lower) == lower.exists()
    other.write_bytes(b"y")
    assert not app.same_file(upper, other)


# --- header helpers -------------------------------------------------------------------


def test_first_skips_placeholders():
    meta = {"a": "?", "b": -999999.0, "c": "", "d": {"e": "F062"}, "f": None, "g": 0, "h": False}
    assert app._first(meta, "a", "b", "c", "f", "missing.key", "d.e") == "F062"
    assert app._first(meta, "g") == 0
    assert app._first(meta, "h") is False
    assert app._first(meta, "a", "b") is None
    assert app._first(None, "a") is None


def test_as_text_is_fits_safe():
    assert app._as_text("  Mosaics \u2013 d\u00e9j\u00e0 vu\n") == "Mosaics ? d?j? vu"
    assert len(app._as_text("x" * 200)) == 68
    assert app._as_text("   ") is None


def test_as_date():
    from astropy.time import Time

    assert app._as_date(Time("2026-10-23T06:38:02.175", scale="utc")) == "2026-10-23T06:38:02.175"
    assert app._as_date("2026-10-23 06:38:02.175") == "2026-10-23T06:38:02.175"
    assert app._as_date("not a date") is None
    assert app._as_date(Time(["2026-10-23T06:00:00", "2026-10-23T07:00:00"])) is None


def test_header_with_nothing_to_read():
    header, note = app.fits_header(None, (8, 8), Path("x.asdf"))
    assert header["ORIGFILE"] == "x.asdf"
    assert header["CREATOR"] == f"{app.APP_NAME} {app.__version__}"
    assert "CTYPE1" not in header and "TELESCOP" not in header
    assert note == "no coordinates in this file"


def test_header_survives_broken_metadata():
    class Broken:
        def __call__(self, *args):
            raise RuntimeError("no transform")

        forward_transform = None

    meta = {"telescope": "ROMAN", "wcs": Broken(), "exposure": {"start_time": object()}}
    header, note = app.fits_header(meta, (8, 8), Path("x.asdf"))
    assert header["TELESCOP"] == "ROMAN"
    assert "CTYPE1" not in header
    assert note.startswith("coordinates left out")


def test_units():
    def unit(meta, shape=(8, 8)):
        return app.fits_header(meta, shape, Path("x.asdf"))[0].get("BUNIT")

    assert unit({"model_type": "MosaicModel"}) == "MJy/sr"
    assert unit({"model_type": "ImageModel", "cal_step": {"flux": "COMPLETE"}}) == "MJy/sr"
    assert unit({"model_type": "ImageModel", "cal_step": {"flux": "INCOMPLETE"}}) == "DN/s"
    assert unit({"model_type": "ImageModel"}) is None
    header, _ = app.fits_header(
        {"cal_step": {"flux": "SKIPPED"}, "photometry": {"conversion_megajanskys": 0.48}},
        (8, 8), Path("x.asdf"),
    )
    assert header["PHOTMJSR"] == 0.48


# --- coordinates ----------------------------------------------------------------------


def _sky_error_in_pixels(header, wcs, shape):
    from astropy.wcs import WCS

    ys, xs = np.mgrid[0 : shape[0] - 1 : 9j, 0 : shape[1] - 1 : 9j]
    ra, dec = wcs(xs, ys)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        px, py = WCS(header).all_world2pix(ra, dec, 0)
    return float(np.max(np.hypot(px - xs, py - ys)))


def test_mosaic_coordinates_are_exact():
    import asdf

    with asdf.open(SAMPLES / "fake_mosaic.asdf") as af:
        wcs = af.tree["roman"]["meta"]["wcs"]
        header, note = app._wcs_header(wcs, (64, 64))
        assert note == "coordinates: exact"
        assert header["CTYPE1"] == "RA---TAN" and header["CTYPE2"] == "DEC--TAN"
        assert "A_ORDER" not in header
        assert _sky_error_in_pixels(header, wcs, (64, 64)) < 1e-6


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


def test_distorted_coordinates_are_fitted():
    size = 2000
    wcs = _distorted_wcs(size)
    header, note = app._wcs_header(wcs, (size, size))
    assert note.startswith("coordinates: fitted to within")
    assert header["CTYPE1"] == "RA---TAN-SIP"
    assert header["WCSFITER"] < 0.01
    assert _sky_error_in_pixels(header, wcs, (size, size)) < 0.02
    # Without the fit, a plain projection is off by pixels: the distortion is real.
    plain = header.copy()
    for key in [k for k in plain if k[:2] in ("A_", "B_") or k[:3] in ("AP_", "BP_")]:
        del plain[key]
    plain["CTYPE1"], plain["CTYPE2"] = "RA---TAN", "DEC--TAN"
    assert _sky_error_in_pixels(plain, wcs, (size, size)) > 1.0


# --- whole conversions ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "shape", "fallback", "note"),
    [
        ("fake_image", (64, 64), False, None),
        ("fake_ramp", (4, 32, 32), False, "no coordinates in this file"),
        ("plain_roman", (48, 48), True, "no coordinates in this file"),
        ("fake_mosaic", (64, 64), True, "coordinates: exact"),
    ],
)
def test_convert_samples(tmp_path, name, shape, fallback, note):
    import asdf
    from astropy.io import fits

    src, dst = SAMPLES / f"{name}.asdf", tmp_path / f"{name}.fits"
    got_shape, got_fallback, got_note = app.convert(src, dst)
    assert got_shape == shape and got_fallback is fallback
    if note is not None:
        assert got_note == note
    with asdf.open(src) as af:
        expected = np.asarray(af.tree["roman"]["data"])
    written = fits.getdata(dst, memmap=False)
    assert written.dtype.newbyteorder("=") == expected.dtype.newbyteorder("=")
    assert np.array_equal(written, expected)
    assert fits.getheader(dst)["ORIGFILE"] == f"{name}.asdf"


def test_mosaic_header(tmp_path):
    from astropy.io import fits

    dst = tmp_path / "out.fits"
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
        assert header[key] == pytest.approx(value) if isinstance(value, float) else header[key] == value
    assert "DETECTOR" not in header  # a mosaic has no single detector
    assert "CALSOFT" not in header  # "none" is a placeholder, not a value


def test_existing_output_is_kept(tmp_path):
    dst = tmp_path / "out.fits"
    dst.write_bytes(b"precious")
    with pytest.raises(app.OutputExists):
        app.convert(SAMPLES / "fake_image.asdf", dst)
    assert dst.read_bytes() == b"precious"
    app.convert(SAMPLES / "fake_image.asdf", dst, overwrite=True)
    assert dst.stat().st_size > 2880


def test_unreadable_file_reports_both_readers(tmp_path):
    bad = tmp_path / "bad.asdf"
    bad.write_bytes(b"this is not an ASDF file")
    with pytest.raises(RuntimeError, match="plain asdf fallback also failed"):
        app.convert(bad, tmp_path / "bad.fits")
    assert not (tmp_path / "bad.fits").exists()


def test_headless(tmp_path, capsys):
    dst = tmp_path / "out.fits"
    args = ["--convert", str(SAMPLES / "fake_mosaic.asdf"), str(dst)]
    assert app.run_headless(args) == 0
    assert "coordinates: exact" in capsys.readouterr().out
    assert app.run_headless(args) == 1  # already exists
    assert app.run_headless(args + ["--overwrite"]) == 0
    assert app.run_headless(["--convert", "only-one-argument"]) == 2

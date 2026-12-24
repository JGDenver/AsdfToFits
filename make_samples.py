"""Writes samples/fake_mosaic.asdf: a tiny synthetic stand-in for a Roman mosaic.

    .venv/bin/python make_samples.py

It has the parts of a real mosaic that the converter reads: a tangent-plane coordinate
object and the main metadata. It is not telescope data, and it is not a valid Roman
product, so the app reads it through its plain-asdf fallback. smoke_test.py uses it to
check that coordinates and metadata reach the FITS header.
"""

from pathlib import Path

import asdf
import astropy.coordinates as coord
import astropy.units as u
import numpy as np
from astropy.modeling import projections
from astropy.time import Time
from gwcs import WCS, coordinate_frames as cf
from gwcs.fitswcs import FITSImagingWCSTransform

HERE = Path(__file__).resolve().parent
SIZE = 64


def main() -> None:
    detector = cf.Frame2D(name="detector", axes_order=(0, 1), unit=(u.pix, u.pix))
    sky = cf.CelestialFrame(reference_frame=coord.ICRS(), name="icrs", unit=(u.deg, u.deg))
    transform = FITSImagingWCSTransform(
        projections.Pix2Sky_TAN(),
        crpix=[-100.5, 200.5],
        crval=[160.0, -57.2],
        cdelt=[0.055 / 3600, 0.055 / 3600],
        pc=[[-1.0, 0.0], [0.0, 1.0]],
    )
    wcs = WCS([(detector, transform), (sky, None)])
    wcs.bounding_box = ((-0.5, SIZE - 0.5), (-0.5, SIZE - 0.5))

    rng = np.random.default_rng(2026)
    data = rng.normal(0.8, 0.05, (SIZE, SIZE)).astype(np.float32)
    meta = {
        "telescope": "ROMAN",
        "model_type": "MosaicModel",
        "product_type": "p_visit_coadd",
        "origin": "synthetic sample",
        "calibration_software_name": "none",
        "calibration_software_version": "0.0.0",
        "instrument": {"name": "WFI", "optical_element": "F062"},
        "coadd_info": {
            "exposure_time": 1200.0,
            "time_first": Time("2026-10-23T06:00:00.000", scale="utc"),
            "time_last": Time("2026-10-23T06:30:00.000", scale="utc"),
            "time_mean": Time("2026-10-23T06:15:00.000", scale="utc"),
        },
        "observation": {"program": 99999},
        "program": {"title": "Synthetic sample, not telescope data"},
        "wcsinfo": {"skycell_name": "sample"},
        "wcs": wcs,
    }
    out = HERE / "samples" / "fake_mosaic.asdf"
    asdf.AsdfFile({"roman": {"meta": meta, "data": data}}).write_to(out)
    print("wrote", out)


if __name__ == "__main__":
    main()

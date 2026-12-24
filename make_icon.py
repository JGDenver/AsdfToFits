"""Draws the app icon: a bright star with Roman-style diffraction spikes.

Roman's six angled secondary-mirror struts give stars twelve spikes (six lines through
the star), unevenly spaced in pairs. This is a stylised version, not a simulated PSF.

    .venv/bin/python make_icon.py      -> icon.png (1024 px) and icon.icns
"""

import shutil
import subprocess
from pathlib import Path

import numpy as np
from PySide6.QtGui import QImage

SIZE = 1024
HERE = Path(__file__).parent


def render(size: int = SIZE) -> np.ndarray:
    rng = np.random.default_rng(7)
    y, x = np.mgrid[0:size, 0:size].astype(np.float64)
    c = (size - 1) / 2
    u = (x - c) / size  # -0.5 .. 0.5
    v = (y - c) / size
    r = np.hypot(u, v)

    # Background: deep-space navy with a soft glow behind the star.
    bg = np.zeros((size, size, 3))
    glow = np.exp(-((r / 0.33) ** 2))
    bg[..., 0] = 0.010 + 0.05 * glow
    bg[..., 1] = 0.020 + 0.08 * glow
    bg[..., 2] = 0.060 + 0.20 * glow
    bg *= (1.0 - 0.35 * (v + 0.5))[..., None] + 0.2

    light = np.zeros((size, size))  # white light
    tint = np.zeros((size, size))  # blue-tinted light (spikes, halo)

    # Faint field stars.
    for _ in range(46):
        sx, sy = rng.uniform(-0.42, 0.42, 2)
        if np.hypot(sx, sy) < 0.12:
            continue
        amp = rng.uniform(0.15, 0.9) ** 2
        sig = rng.uniform(0.0022, 0.0045)
        light += amp * np.exp(-(((u - sx) ** 2 + (v - sy) ** 2) / (2 * sig**2)))

    # Six spike lines = twelve spikes, in three pairs split about 0, 60 and 120 degrees.
    split = 13.0
    angles = [base + s for base in (90.0, 30.0, 150.0) for s in (-split, split)]
    lengths = [0.36, 0.36, 0.33, 0.33, 0.33, 0.33]
    for ang, length in zip(angles, lengths):
        t = np.deg2rad(ang)
        along = u * np.cos(t) + v * np.sin(t)
        across = -u * np.sin(t) + v * np.cos(t)
        a = np.abs(along)
        width = 0.0030 + 0.004 * np.exp(-a / 0.05)
        profile = np.exp(-((across / width) ** 2))
        falloff = 1.0 / (1.0 + (a / (0.33 * length)) ** 2.6)
        fringes = 0.82 + 0.18 * np.cos(a * 2 * np.pi / 0.021) ** 2  # diffraction beading
        soft = np.exp(-((across / (width * 4)) ** 2)) * 0.10
        tint += (profile + soft) * falloff * fringes * 1.5

    # Star core, Airy-like ring and halo.
    light += 6.0 * np.exp(-((r / 0.018) ** 2))
    light += 1.4 * np.exp(-((r / 0.045) ** 2))
    tint += 0.35 * np.exp(-(((r - 0.060) / 0.007) ** 2))
    tint += 0.55 / (1.0 + (r / 0.035) ** 2.2)

    img = bg.copy()
    img += light[..., None] * np.array([1.0, 0.97, 0.90])
    img += tint[..., None] * np.array([0.72, 0.86, 1.0])
    img = 1.0 - np.exp(-1.6 * img)  # tone-map so the core saturates smoothly

    # macOS icon shape: rounded "squircle" with a margin, antialiased.
    half, power = 0.402, 5.0
    d = (np.abs(u) / half) ** power + (np.abs(v) / half) ** power
    edge = 1.5 * power / (half * size)
    alpha = np.clip((1.0 - d) / edge + 0.5, 0.0, 1.0)
    rim = np.clip(1.0 - np.abs(1.0 - d) / (edge * 3), 0.0, 1.0)
    img += 0.05 * rim[..., None]

    rgba = np.dstack([np.clip(img, 0, 1), alpha])
    return (rgba * 255).round().astype(np.uint8)


def write_ico(image, path) -> None:
    """Windows .ico holding PNG-compressed copies of the icon at the usual sizes."""
    import struct

    from PySide6.QtCore import QBuffer, QIODevice, Qt

    blobs = []
    for px in (16, 24, 32, 48, 64, 128, 256):
        small = image.scaled(
            px, px, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        small.save(buf, "PNG")
        blobs.append((px, bytes(buf.data())))
    offset = 6 + 16 * len(blobs)
    out = struct.pack("<HHH", 0, 1, len(blobs))
    for px, blob in blobs:
        out += struct.pack("<BBBBHHII", px % 256, px % 256, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    path.write_bytes(out + b"".join(blob for _, blob in blobs))


def main() -> None:
    rgba = np.ascontiguousarray(render())
    image = QImage(rgba.data, SIZE, SIZE, 4 * SIZE, QImage.Format.Format_RGBA8888)
    png = HERE / "icon.png"
    image.save(str(png))
    write_ico(image, HERE / "icon.ico")

    iconset = HERE / "icon.iconset"
    shutil.rmtree(iconset, ignore_errors=True)
    iconset.mkdir()
    for px in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            name = f"icon_{px}x{px}{'@2x' if scale == 2 else ''}.png"
            subprocess.run(
                ["sips", "-z", str(px * scale), str(px * scale), str(png), "--out", str(iconset / name)],
                check=True,
                capture_output=True,
            )
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(HERE / "icon.icns")], check=True)
    shutil.rmtree(iconset)
    print("wrote", png, HERE / "icon.ico", "and", HERE / "icon.icns")


if __name__ == "__main__":
    main()

"""Validate fixed-size viewport evidence and render a print-resolution PNG heatmap."""

from io import BytesIO
from math import log10
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

from ..cas import atomic_write

PRINT_DPI = 300
_DPI_TOLERANCE = 0.5


def _read(path, dpi):
    with Image.open(path) as image:
        metadata = image.info.get("dpi")
        if getattr(image, "n_frames", 1) != 1 or min(image.size) < 16 or image.width * image.height > 20_000_000:
            raise ValueError("expected one usable image of at most 20 megapixels")
        if dpi is not None and (not metadata or any(abs(value - dpi) > _DPI_TOLERANCE for value in metadata)):
            raise ValueError(f"image metadata requires {dpi} DPI on both axes")
        rgba = image.convert("RGBA")
        canvas = Image.new("RGBA", image.size, (0, 0, 0, 255))
        pixels = np.asarray(Image.alpha_composite(canvas, rgba).convert("RGB"))
    if int(pixels.max()) <= 3 or int(np.ptp(pixels, axis=(0, 1)).max()) <= 3:
        raise ValueError("image is black, blank, or uniform")
    corners = pixels[[0, 0, -1, -1], [0, -1, 0, -1]]
    background = np.median(corners, axis=0)
    foreground = np.max(np.abs(pixels - background), axis=2) > 8
    bbox = _bounds(foreground)
    if bbox is None or np.count_nonzero(foreground) < 4:
        raise ValueError("image has no resolved foreground")
    return pixels, {"width": pixels.shape[1], "height": pixels.shape[0],
                    "dpi": list(metadata) if metadata else None, "foreground_bbox_px": bbox}


def _bounds(mask):
    y, x = np.nonzero(mask)
    return [int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1] if len(x) else None


def _save_png(pixels, target):
    image = Image.fromarray(pixels)
    stream = BytesIO()
    image.save(stream, format="PNG", dpi=(PRINT_DPI, PRINT_DPI))
    atomic_write(Path(target), stream.getvalue())


def export_viewport(source, target):
    """Assign physical print size from the captured pixels, preserving native resolution."""
    pixels, _ = _read(source, None)
    _save_png(pixels, target)
    _, receipt = _read(target, PRINT_DPI)
    receipt["print_size_in"] = [receipt["width"] / PRINT_DPI, receipt["height"] / PRINT_DPI]
    return receipt


def _ssim(first, second):
    def window(values):
        return gaussian_filter(values, sigma=(1.5, 1.5, 0), truncate=3.5)

    mu, nu = window(first), window(second)
    var1, var2 = window(first * first) - mu * mu, window(second * second) - nu * nu
    covariance = window(first * second) - mu * nu
    c1, c2 = (.01 * 255) ** 2, (.03 * 255) ** 2
    return float(np.clip(np.mean(((2 * mu * nu + c1) * (2 * covariance + c2)) /
                                 ((mu * mu + nu * nu + c1) * (var1 + var2 + c2))), -1, 1))


def compare_visuals(before, after, heatmap, *, threshold=8):
    if type(threshold) is not int or not 0 <= threshold < 255:
        raise ValueError("threshold must be an 8-bit RGB delta")
    left, left_meta = _read(before, PRINT_DPI)
    right, right_meta = _read(after, PRINT_DPI)
    if left.shape != right.shape:
        raise ValueError("visual comparison requires matching pixel dimensions")
    left, right = left.astype(np.float64), right.astype(np.float64)
    delta = left - right
    mse = float(np.mean(delta * delta))
    magnitude = np.max(np.abs(delta), axis=2)
    changed = magnitude > threshold
    # Fixed black-red-yellow scale so heatmaps remain comparable across reports.
    visible = np.where(changed, magnitude, 0)
    heat = np.stack([np.minimum(visible * 3, 255), np.maximum(visible * 1.5 - 127.5, 0),
                     np.zeros_like(visible)], axis=-1).astype(np.uint8)
    _save_png(heat, heatmap)
    return {"before": left_meta, "after": right_meta, "mse": mse,
            "psnr_db": 10 * log10(255**2 / mse) if mse else None, "ssim": _ssim(left, right),
            "pixel_equal": mse == 0, "changed_pixels": int(np.count_nonzero(changed)),
            "difference_bbox_px": _bounds(changed),
            "foreground_bbox_changed": left_meta["foreground_bbox_px"] != right_meta["foreground_bbox_px"],
            "heatmap": str(heatmap), "dpi": PRINT_DPI}

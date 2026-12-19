"""Reframing for social media: a 9:16, 1:1 or 4:5 crop that follows the kept
objects, moving smoothly.

The crop is as large as the frame allows at the new shape (a 16:9 video
becomes a full-height 9:16 strip), and slides along the free direction to
keep the kept objects' centre in view, smoothed over about a second so it
glides rather than jitters. Frames where nothing is kept hold the nearest
position.
"""

from __future__ import annotations

import cv2
import numpy as np

SHAPES = {  # key: (width, height, name)
    "9:16": (9, 16, "Vertical 9:16 (TikTok, Reels, Shorts)"),
    "1:1": (1, 1, "Square 1:1"),
    "4:5": (4, 5, "Portrait 4:5 (Instagram)"),
}


def crop_size(width: int, height: int, shape: str) -> tuple[int, int]:
    """The largest crop of the frame with the shape's proportions (even sizes)."""
    aw, ah, _ = SHAPES[shape]
    if width * ah > height * aw:  # frame wider than the shape: full height
        ch, cw = height, height * aw / ah
    else:
        cw, ch = width, width * ah / aw
    return max(2, int(cw) // 2 * 2), max(2, int(ch) // 2 * 2)


def _fill(values: np.ndarray, default: float) -> np.ndarray:
    """Missing (NaN) entries take the nearest known value; all missing: default."""
    known = np.nonzero(~np.isnan(values))[0]
    if len(known) == 0:
        return np.full_like(values, default)
    idx = np.arange(len(values))
    return np.interp(idx, known, values[known])


def crop_path(project, start: int, end: int, shape: str) -> list[tuple[int, int]]:
    """Top-left corner of the crop, in full-resolution pixels, for frames start..end."""
    info = project.info
    W, H = info.width, info.height
    cw, ch = crop_size(W, H, shape)
    kept = [o.id for o in project.objects.values() if o.keep]
    sx, sy = W / project.work_size[0], H / project.work_size[1]
    n = end - start + 1
    cx, cy = np.full(n, np.nan), np.full(n, np.nan)
    for i, f in enumerate(range(start, end + 1)):
        masks = [m for o in kept for m in [project.cache.get(o, f)] if m is not None]
        if not masks:
            continue
        m = np.maximum.reduce(masks) > 127
        if not m.any():
            continue
        ys, xs = np.nonzero(m)
        # The middle of what's kept, weighted toward its top (faces and heads).
        cx[i] = (xs.min() + xs.max()) / 2 * sx
        cy[i] = (ys.min() + (ys.max() - ys.min()) * 0.4) * sy
    cx, cy = _fill(cx, W / 2), _fill(cy, H / 2)
    sigma = max(1.0, 0.35 * info.fps)  # about a second of smoothing either side
    k = int(3 * sigma) * 2 + 1
    if n > 1:
        cx = cv2.GaussianBlur(cx.reshape(1, -1).astype(np.float32), (k, 1), sigma,
                              borderType=cv2.BORDER_REPLICATE).ravel()
        cy = cv2.GaussianBlur(cy.reshape(1, -1).astype(np.float32), (k, 1), sigma,
                              borderType=cv2.BORDER_REPLICATE).ravel()
    xs = np.clip(np.round(cx - cw / 2), 0, W - cw).astype(int)
    ys = np.clip(np.round(cy - ch / 2), 0, H - ch).astype(int)
    return list(zip(xs.tolist(), ys.tolist()))


def bitrate_for(max_mb: float, seconds: float, audio: bool) -> int:
    """Video bits per second so the whole file stays under `max_mb` megabytes."""
    budget = max_mb * 1e6 * 8 * 0.92  # leave room for the container
    if audio:
        budget -= 128_000 * seconds
    return max(150_000, int(budget / max(0.1, seconds)))

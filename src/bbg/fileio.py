"""File helpers that also behave on Windows.

- OpenCV's imread/imwrite can't open paths with non-ASCII characters on
  Windows (an accented user name, a OneDrive folder in another language), so
  images are encoded and decoded in memory and the bytes written by Python.
- Windows won't replace a file another thread has open for a moment (the
  preview reading a mask while tracking rewrites it), so replacing retries
  briefly instead of failing.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import cv2
import numpy as np


def replace(src: str | os.PathLike, dst: str | os.PathLike, attempts: int = 50) -> None:
    """os.replace, retried for up to ~1 s while the target is briefly locked."""
    for i in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if i == attempts - 1:
                raise
            time.sleep(0.02)


def imwrite(path: str | os.PathLike, image: np.ndarray, params: list[int] | None = None) -> None:
    ext = Path(path).suffix or ".png"
    ok, buf = cv2.imencode(ext, image, params or [])
    if not ok:
        raise OSError(f"cannot encode {path}")
    Path(path).write_bytes(buf.tobytes())


def imread(path: str | os.PathLike, flags: int = cv2.IMREAD_COLOR, attempts: int = 5) -> np.ndarray | None:
    """The image, or None if it doesn't exist or can't be read."""
    for i in range(attempts):
        try:
            data = np.fromfile(str(path), dtype=np.uint8)
        except FileNotFoundError:
            return None
        except PermissionError:  # being replaced right now (Windows)
            time.sleep(0.01)
            continue
        if data.size == 0:
            return None
        return cv2.imdecode(data, flags)
    return None


def unique_path(path: str | os.PathLike) -> Path:
    """`path`, or `name 2.ext`, `name 3.ext`… if it is taken."""
    path = Path(path)
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem} {n}{path.suffix}")
        if not cand.exists():
            return cand
        n += 1

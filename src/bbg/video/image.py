"""Photos, read like a one-frame video.

`ImageReader` has VideoReader's interface (info, frame, iter_frames, pts,
time, ...), so a photo goes through selection, "tracking" (nothing to do)
and saving like a video. Pillow decodes it and turns it the right way up
(the EXIF orientation phones write); HEIC/HEIF photos (iPhones) open when
pillow-heif is installed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterator

import cv2
import numpy as np

from .reader import VideoInfo

PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".heic", ".heif")

try:  # iPhone photos
    from pillow_heif import register_heif_opener

    register_heif_opener()
except Exception:
    pass


def is_photo(path: str | Path) -> bool:
    return Path(path).suffix.lower() in PHOTO_EXTS


def load_rgb(path: str | Path) -> np.ndarray:
    """The photo as RGB uint8, the right way up."""
    from PIL import Image, ImageOps

    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        if im.mode in ("RGBA", "LA", "P") or (im.mode == "PA"):
            # Transparent parts become white, not black.
            im = im.convert("RGBA")
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, im)
        return np.asarray(im.convert("RGB")).copy()


class ImageReader:
    def __init__(self, path: str, hwaccel: bool = True, cache_frames: int = 8):
        self.path = str(path)
        try:
            self._rgb = load_rgb(self.path)
        except Exception as e:
            raise ValueError(f"{self.path}: cannot read this picture ({e})") from e
        h, w = self._rgb.shape[:2]
        self.info = VideoInfo(path=self.path, width=w, height=h, rotation=0, n_frames=1, fps=1.0,
                              time_base=(1, 1), duration=1.0, codec="image", pix_fmt="rgb24",
                              bit_depth=8, variable_frame_rate=False, has_audio=False,
                              color_primaries=None, color_trc=None, colorspace=None, color_range=None)

    @property
    def n_frames(self) -> int:
        return 1

    def pts(self, index: int) -> int:
        return 0

    def time(self, index: int) -> float:
        return 0.0

    def keyframe_before(self, index: int) -> int:
        return 0

    def frame(self, index: int, size: tuple[int, int] | None = None, fmt: str = "rgb24") -> np.ndarray:
        if index != 0:
            raise IndexError(index)
        arr = self._rgb
        if size is not None and size != (arr.shape[1], arr.shape[0]):
            arr = cv2.resize(arr, size, interpolation=cv2.INTER_AREA)
        if fmt == "rgb48le":
            arr = arr.astype(np.uint16) * 257
        return arr

    def iter_frames(self, start: int, end: int, size: tuple[int, int] | None = None,
                    fmt: str = "rgb24") -> Iterator[tuple[int, np.ndarray]]:
        if min(start, end) <= 0 <= max(start, end):
            yield 0, self.frame(0, size, fmt)

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def open_media(path: str | Path, hwaccel: bool = True, cache_frames: int = 8):
    """A VideoReader for a video, an ImageReader for a photo."""
    from .reader import VideoReader

    if is_photo(path):
        return ImageReader(str(path), hwaccel=hwaccel, cache_frames=cache_frames)
    return VideoReader(str(path), hwaccel=hwaccel, cache_frames=cache_frames)

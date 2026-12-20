"""Erasing removed objects: filling in what was behind them from other frames.

For each frame, nearby frames are lined up with it (ORB features matched
outside the objects, then a homography found with RANSAC, so a panning or
shaking camera is handled) and the hole is filled from the nearest frames
where that spot shows background: not covered by the removed objects, nor
by any other tracked object (someone else walking through would otherwise
be copied in). Whatever is never seen (an object that never
moves) is painted in from around it (OpenCV's Telea inpainting), which is
softer.

Frames are kept in a sliding window around the one being filled, at most
1920 pixels on the long side (larger videos are filled at that size and the
patch scaled up), so saving reads the video once, in order. Jumping about
(the preview) rebuilds the window around the new frame.
"""

from __future__ import annotations

from collections import OrderedDict

import cv2
import numpy as np

FILL_LONG_SIDE = 1920
ALIGN_LONG_SIDE = 640


def _fit(width: int, height: int, long_side: int) -> tuple[int, int]:
    s = min(1.0, long_side / max(width, height))
    return max(2, int(round(width * s))), max(2, int(round(height * s)))


class EraseFill:
    def __init__(self, project, object_ids: list[int], window: int = 40, step: int = 2,
                 max_sources: int = 12, grow: float = 0.006, long_side: int = FILL_LONG_SIDE):
        self.p = project
        self.ids = list(object_ids)
        self.all_ids = list(project.objects)  # in other frames, any object hides the background
        self.window, self.step, self.max_sources = window, step, max_sources
        info = project.info
        self.full = (info.width, info.height)
        self.size = _fit(info.width, info.height, long_side)
        self.align_size = _fit(info.width, info.height, ALIGN_LONG_SIDE)
        self.grow_px = max(2, int(round(grow * max(self.size))))  # covers the outline's last pixels
        self.reader = project.reader(hwaccel=False)
        self._buf: OrderedDict[int, tuple] = OrderedDict()
        self._it = None
        self._next = None  # the next frame index the forward reader will give
        self._orb = cv2.ORB_create(1500)

    # -- the window of frames ----------------------------------------------------

    def _hole(self, idx: int, size: tuple[int, int], ids: list[int] | None = None) -> np.ndarray:
        masks = [m for o in (self.ids if ids is None else ids) for m in [self.p.cache.get(o, idx)] if m is not None]
        if not masks:
            return np.zeros((size[1], size[0]), bool)
        m = cv2.resize(np.maximum.reduce(masks), size, interpolation=cv2.INTER_LINEAR) > 64
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * self.grow_px + 1,) * 2)
        return cv2.dilate(m.astype(np.uint8), k) > 0

    def _entry(self, idx: int, rgb: np.ndarray):
        if rgb.dtype == np.uint16:
            rgb = (rgb >> 8).astype(np.uint8)
        frame = cv2.resize(rgb, self.size, interpolation=cv2.INTER_AREA) if rgb.shape[1::-1] != self.size else rgb
        hole = self._hole(idx, self.size)
        busy = self._hole(idx, self.size, self.all_ids) | hole  # not background here
        grey = cv2.cvtColor(cv2.resize(frame, self.align_size, interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
        small_busy = cv2.resize(busy.astype(np.uint8), self.align_size, interpolation=cv2.INTER_NEAREST) > 0
        kp, des = self._orb.detectAndCompute(grey, (~small_busy).astype(np.uint8) * 255)
        return frame, hole, grey, kp, des, busy

    def _want(self, idx: int) -> set[int]:
        """Every `step`-th frame (by absolute number, so the window slides) near idx."""
        n = self.p.info.n_frames
        lo, hi = max(0, idx - self.window), min(n - 1, idx + self.window)
        return {f for f in range(lo, hi + 1) if f % self.step == 0}

    def _fill_window(self, idx: int) -> None:
        want = self._want(idx)
        for f in [f for f in self._buf if f not in want and f != idx]:
            del self._buf[f]
        missing = sorted(f for f in want if f not in self._buf)
        if not missing:
            return
        first, last = missing[0], missing[-1]
        if self._next is None or self._next > first or first - self._next > 2 * self.window:
            self._it = self.reader.iter_frames(first, self.p.info.n_frames - 1)  # a jump: seek
            self._next = first
        while self._next <= last:
            try:
                f, rgb = next(self._it)
            except StopIteration:
                self._next = None
                break
            self._next = f + 1
            if f in want and f not in self._buf:
                self._buf[f] = self._entry(f, rgb)

    # -- lining frames up ---------------------------------------------------------

    def _homography(self, src, dst) -> np.ndarray | None:
        """Source -> target, in fill-size pixels; None if they can't be lined up."""
        _, _, g1, kp1, d1, _ = src
        _, _, g2, kp2, d2, _ = dst
        sx = self.size[0] / self.align_size[0]
        if d1 is not None and d2 is not None and len(kp1) >= 12 and len(kp2) >= 12:
            matches = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(d1, d2)
            if len(matches) >= 12:
                a = np.float32([kp1[m.queryIdx].pt for m in matches])
                b = np.float32([kp2[m.trainIdx].pt for m in matches])
                H, inl = cv2.findHomography(a, b, cv2.RANSAC, 3.0)
                if H is not None and inl is not None and inl.sum() >= max(12, 0.3 * len(matches)):
                    S = np.diag([sx, sx, 1.0])
                    H = S @ H @ np.linalg.inv(S)
                    det = np.linalg.det(H[:2, :2])
                    if 0.5 < det < 2.0:
                        return H
        # No texture to match: a still camera looks the same outside the objects.
        both = ~(cv2.resize(src[5].astype(np.uint8), self.align_size) > 0) & \
            ~(cv2.resize(dst[5].astype(np.uint8), self.align_size) > 0)
        if both.mean() > 0.3 and np.abs(g1.astype(np.int16) - g2.astype(np.int16))[both].mean() < 6:
            return np.eye(3)
        return None

    # -- filling ---------------------------------------------------------------------

    def background(self, idx: int, rgb: np.ndarray) -> np.ndarray:
        """`rgb` (full size) with the removed objects filled in: the background to
        put behind the frame wherever the objects were."""
        self._fill_window(idx)
        if idx not in self._buf:
            self._buf[idx] = self._entry(idx, rgb)
        target = self._buf[idx]
        frame, hole = target[0], target[1]
        out8 = rgb if rgb.dtype == np.uint8 else (rgb >> 8).astype(np.uint8)
        if not hole.any():
            return out8.copy()
        filled = frame.copy()
        left = hole.copy()
        w, h = self.size
        order = sorted((f for f in self._buf if f != idx), key=lambda f: abs(f - idx))
        tried = 0
        for f in order:
            if tried >= self.max_sources or not left.any():
                break
            src = self._buf[f]
            H = self._homography(src, target)
            if H is None:
                continue
            tried += 1
            warped = cv2.warpPerspective(src[0], H, (w, h), flags=cv2.INTER_LINEAR)
            covered = cv2.warpPerspective(src[5].astype(np.uint8), H, (w, h), flags=cv2.INTER_NEAREST,
                                          borderValue=1) > 0
            use = left & ~covered
            filled[use] = warped[use]
            left &= ~use
        if left.any():  # never seen: paint it in from around it
            filled = cv2.inpaint(filled, left.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA)
        out = out8.copy()
        size = (rgb.shape[1], rgb.shape[0])  # full size when saving, preview size in the window
        if self.size != size:
            filled = cv2.resize(filled, size, interpolation=cv2.INTER_CUBIC)
            hole = cv2.resize(hole.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST) > 0
        out[hole] = filled[hole]
        return out

    def close(self) -> None:
        self.reader.close()

"""Render the result: kept objects over the chosen background, full resolution."""

from __future__ import annotations

import threading
import time
from fractions import Fraction
from collections import OrderedDict
from dataclasses import dataclass, field, replace
from typing import Callable

import numpy as np

from .composite import BackgroundSource, compose, union
from .masks.refine import refine_alpha, temporal_blend
from .project import Project
from .tracking import owner_ranges
from .video.writer import FORMATS, VideoWriter


@dataclass
class ExportReport:
    path: str
    format: str
    frames: int = 0
    seconds: float = 0.0
    untracked_frames: int = 0  # frames where a kept object had no mask
    audio_error: str | None = None
    cancelled: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def fps(self) -> float:
        return self.frames / self.seconds if self.seconds > 0 else 0.0


class _UnionCache:
    def __init__(self, project: Project, kept: list[int]):
        self.p, self.kept = project, kept
        self._c: OrderedDict = OrderedDict()
        # Frames each object should have a mask on; outside them it is absent.
        self._covered = {}
        for o in kept:
            c = np.zeros(project.info.n_frames, bool)
            for lo, hi, _, _ in owner_ranges(project, o):
                c[lo:hi + 1] = True
            self._covered[o] = c

    def get(self, idx: int) -> tuple[np.ndarray | None, bool]:
        if idx < 0 or idx >= self.p.info.n_frames:
            return None, True
        if idx not in self._c:
            masks = [self.p.cache.get(o, idx) for o in self.kept]
            complete = all(m is not None or not self._covered[o][idx]
                           for o, m in zip(self.kept, masks))
            self._c[idx] = (union(masks, self.p.work_size), complete)
            while len(self._c) > 4:
                self._c.popitem(last=False)
        return self._c[idx]


# A photo is saved as one picture: a PNG (see-through, or on the background
# if one is set) or a JPEG (on the background; JPEG has no transparency).
PHOTO_FORMATS = {"png": ("PNG (see-through)", ".png"), "jpg": ("JPEG, with a background", ".jpg")}


def check_format(project: Project, fmt: str) -> None:
    if project.is_photo:
        if fmt not in PHOTO_FORMATS:
            raise ValueError("a photo is saved as a PNG or a JPEG")
        if fmt == "jpg" and project.background.mode == "transparent":
            raise ValueError("JPEG has no transparency: choose a background, or save a PNG")
        return
    spec = FORMATS[fmt]
    if fmt not in ("matte",) and not spec.alpha and project.background.mode == "transparent":
        raise ValueError(f"{spec.title} has no alpha channel: choose a background "
                         "(colour, image, blur or video) or an alpha format")


def _soft_edges(project: Project, matter, rep: ExportReport):
    """The matting model when soft edges are on and can run, else None (with a warning)."""
    if not project.edges.hair:
        return None
    from . import matting

    if matter is not None:
        return matter
    if not matting.available():
        rep.warnings.append("soft edges need PyTorch, which this BBG doesn't have: saved with normal edges")
        return None
    if not matting.model_cached():
        matting.download()
    return matting.Matter().load()


def _apply_soft(matter, frame, alpha):
    """Soft edges, and the foreground's own colours where they're soft."""
    from .matting import estimate_foreground

    alpha = matter.refine(frame, alpha)
    return estimate_foreground(frame, alpha), alpha


def export(project: Project, out_path: str, fmt: str,
           on_progress: Callable[[int, int], None] | None = None,
           cancel: threading.Event | None = None,
           start: int = 0, end: int | None = None, matter=None) -> ExportReport:
    check_format(project, fmt)
    if project.is_photo:
        return _export_photo(project, out_path, fmt, matter)
    spec = FORMATS[fmt]
    info = project.info
    if start == 0 and end is None:
        start, end = project.frame_range()
    end = info.n_frames - 1 if end is None else end
    deep = info.bit_depth > 8 and fmt in ("prores4444", "matte", "png")
    pix = "rgb48le" if deep else "rgb24"
    kept = [o.id for o in project.objects.values() if o.keep]
    unions = _UnionCache(project, kept)
    bg = BackgroundSource(project.background, info.size)
    rep = ExportReport(path=str(out_path), format=fmt)
    if not kept:
        rep.warnings.append("no objects are kept: the result is empty")
    matter = _soft_edges(project, matter, rep)
    cancel = cancel or threading.Event()
    t0 = time.perf_counter()
    reader = project.reader()
    # A trimmed export starts at 0, its audio from the same moment.
    tb = Fraction(*info.time_base)
    base = reader.pts(start) if start > 0 else 0
    audio_end = None
    if end < info.n_frames - 1:  # up to where the next frame would have started
        audio_end = float(reader.pts(end + 1) * tb)
    writer = VideoWriter(out_path, fmt, info, audio_start=float(base * tb), audio_end=audio_end)
    rep.audio_error = getattr(writer, "audio_error", None)
    try:
        total = end - start + 1
        for idx, frame in reader.iter_frames(start, end, fmt=pix):
            if cancel.is_set():
                rep.cancelled = True
                break
            cur, complete = unions.get(idx)
            if not complete:
                rep.untracked_frames += 1
            s = project.edges
            if s.temporal > 0:
                prev, _ = unions.get(idx - 1)
                nxt, _ = unions.get(idx + 1)
                cur = temporal_blend(prev, cur, nxt, s.temporal)
            alpha = refine_alpha(cur, frame, s)
            if matter is not None:
                frame, alpha = _apply_soft(matter, frame, alpha)
            if fmt == "matte":
                scale = 65535.0 if deep else 255.0
                img = np.clip(alpha * scale + 0.5, 0, scale).astype(np.uint16 if deep else np.uint8)
            else:
                background = bg.frame(idx, frame)
                img = compose(frame, alpha, background)
                if spec.alpha and img.shape[2] == 3:
                    full = np.iinfo(img.dtype).max
                    img = np.dstack([img, np.full(img.shape[:2], full, img.dtype)])
            writer.write(img, reader.pts(idx) - base)
            rep.frames += 1
            if on_progress:
                on_progress(rep.frames, total)
    finally:
        writer.close()
        reader.close()
        bg.close()
        rep.seconds = time.perf_counter() - t0
    if rep.untracked_frames:
        rep.warnings.append(f"{rep.untracked_frames} frame(s) have a kept object that is not "
                            "tracked yet: run Track first")
    return rep


def _export_photo(project: Project, out_path: str, fmt: str, matter=None) -> ExportReport:
    """One picture at full size: the kept objects over the background (or
    see-through, for a PNG with no background)."""
    import cv2

    from .fileio import imwrite

    t0 = time.perf_counter()
    rep = ExportReport(path=str(out_path), format=fmt)
    kept = [o.id for o in project.objects.values() if o.keep]
    if not kept:
        rep.warnings.append("no objects are kept: the result is empty")
    info = project.info
    with project.reader() as reader:
        frame = reader.frame(0)
    alpha = refine_alpha(union([project.cache.get(o, 0) for o in kept], project.work_size), frame,
                         replace(project.edges, temporal=0.0))
    matter = _soft_edges(project, matter, rep)
    if matter is not None:
        frame, alpha = _apply_soft(matter, frame, alpha)
    bg = BackgroundSource(project.background, info.size)
    try:
        background = bg.frame(0, frame)
    finally:
        bg.close()
    if background is None:  # see-through
        a8 = np.clip(alpha * 255 + 0.5, 0, 255).astype(np.uint8)
        out = cv2.cvtColor(np.dstack([frame, a8]), cv2.COLOR_RGBA2BGRA)
    else:
        out = cv2.cvtColor(compose(frame, alpha, background), cv2.COLOR_RGB2BGR)
    params = [cv2.IMWRITE_JPEG_QUALITY, 95] if fmt == "jpg" else [cv2.IMWRITE_PNG_COMPRESSION, 3]
    imwrite(out_path, out, params)
    rep.frames = 1
    rep.seconds = time.perf_counter() - t0
    return rep

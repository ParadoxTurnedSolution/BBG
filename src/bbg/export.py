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
    if fmt == "gif":  # GIF keeps see-through parts see-through (fully or not at all)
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


class _Look:
    """What a saved frame looks like: the alpha (the picked objects', or in
    remove mode everything but them) and what goes behind (the background,
    or in remove mode with "erase", the scene filled in from other frames)."""

    def __init__(self, project: Project, matter, picked: list[int]):
        self.matter = matter
        self.remove = project.mode == "remove"
        self.bg = BackgroundSource(project.background, project.info.size)
        self.eraser = None
        if self.remove and project.background.mode == "erase":
            from .erase import EraseFill

            self.eraser = EraseFill(project, picked)

    def apply(self, frame: np.ndarray, obj_alpha: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(frame to put in front, its alpha). With soft edges, edge pixels get
        the foreground's own colours, so the old surroundings don't show as a halo."""
        a = obj_alpha
        if self.matter is not None:
            a = self.matter.refine(frame, a)
        if self.remove:
            a = 1.0 - a
        if self.matter is not None:
            from .matting import estimate_foreground

            frame = estimate_foreground(frame, a)
        return frame, a

    def background(self, idx: int, original: np.ndarray) -> np.ndarray | None:
        if self.eraser is not None:
            return self.eraser.background(idx, original)
        return self.bg.frame(idx, original)

    def close(self) -> None:
        self.bg.close()
        if self.eraser is not None:
            self.eraser.close()


def _nothing_picked(project: Project, picked: list[int], rep: ExportReport) -> None:
    if not picked:
        rep.warnings.append("nothing is picked to remove: the video is unchanged" if project.mode == "remove"
                            else "no objects are kept: the result is empty")


def export(project: Project, out_path: str, fmt: str,
           on_progress: Callable[[int, int], None] | None = None,
           cancel: threading.Event | None = None,
           start: int = 0, end: int | None = None, matter=None, shape: str | None = None,
           max_mb: float | None = None) -> ExportReport:
    """`shape` ("9:16", "1:1", "4:5"): a crop that follows the kept objects
    (bbg.reframe); `max_mb`: keep the file under this many megabytes."""
    check_format(project, fmt)
    if project.is_photo:
        return _export_photo(project, out_path, fmt, matter)
    info = project.info
    if start == 0 and end is None:
        start, end = project.frame_range()
    end = info.n_frames - 1 if end is None else end
    if fmt == "gif":
        return _export_gif(project, out_path, start, end, on_progress, cancel, matter, shape)
    spec = FORMATS[fmt]
    crop, out_info = None, info
    if shape:
        from .reframe import crop_path, crop_size

        cw, ch = crop_size(info.width, info.height, shape)
        crop = (crop_path(project, start, end, shape), cw, ch)
        out_info = replace(info, width=cw, height=ch)
    bitrate = None
    if max_mb:
        from .reframe import bitrate_for

        bitrate = bitrate_for(max_mb, (end - start + 1) / max(1e-6, info.fps), info.has_audio)
    deep = info.bit_depth > 8 and fmt in ("prores4444", "matte", "png")
    pix = "rgb48le" if deep else "rgb24"
    kept = [o.id for o in project.objects.values() if o.keep]
    unions = _UnionCache(project, kept)
    rep = ExportReport(path=str(out_path), format=fmt)
    _nothing_picked(project, kept, rep)
    matter = _soft_edges(project, matter, rep)
    look = _Look(project, matter, kept)
    cancel = cancel or threading.Event()
    t0 = time.perf_counter()
    reader = project.reader()
    # A trimmed export starts at 0, its audio from the same moment.
    tb = Fraction(*info.time_base)
    base = reader.pts(start) if start > 0 else 0
    audio_end = None
    if end < info.n_frames - 1:  # up to where the next frame would have started
        audio_end = float(reader.pts(end + 1) * tb)
    writer = VideoWriter(out_path, fmt, out_info, audio_start=float(base * tb), audio_end=audio_end,
                         bitrate=bitrate)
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
            original = frame
            frame, alpha = look.apply(frame, refine_alpha(cur, frame, s))
            if fmt == "matte":
                scale = 65535.0 if deep else 255.0
                img = np.clip(alpha * scale + 0.5, 0, scale).astype(np.uint16 if deep else np.uint8)
            else:
                img = compose(frame, alpha, look.background(idx, original))
                if spec.alpha and img.shape[2] == 3:
                    full = np.iinfo(img.dtype).max
                    img = np.dstack([img, np.full(img.shape[:2], full, img.dtype)])
            if crop is not None:
                (x, y), cw, ch = crop[0][idx - start], crop[1], crop[2]
                img = np.ascontiguousarray(img[y:y + ch, x:x + cw])
            writer.write(img, reader.pts(idx) - base)
            rep.frames += 1
            if on_progress:
                on_progress(rep.frames, total)
    finally:
        writer.close()
        reader.close()
        look.close()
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
    _nothing_picked(project, kept, rep)
    with project.reader() as reader:
        original = reader.frame(0)
    matter = _soft_edges(project, matter, rep)
    look = _Look(project, matter, kept)
    try:
        frame, alpha = look.apply(original, refine_alpha(
            union([project.cache.get(o, 0) for o in kept], project.work_size), original,
            replace(project.edges, temporal=0.0)))
        background = look.background(0, original)
    finally:
        look.close()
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


GIF_FPS = 15
GIF_WIDTH = 480


def _export_gif(project: Project, out_path: str, start: int, end: int, on_progress, cancel, matter,
                shape: str | None) -> ExportReport:
    """A looping GIF: at most 15 frames a second and 480 pixels wide (GIFs are
    big); see-through where the background is, otherwise on the background."""
    import cv2
    from PIL import Image

    t0 = time.perf_counter()
    rep = ExportReport(path=str(out_path), format="gif")
    info = project.info
    kept = [o.id for o in project.objects.values() if o.keep]
    _nothing_picked(project, kept, rep)
    matter = _soft_edges(project, matter, rep)
    step = max(1, int(round(info.fps / GIF_FPS)))
    wanted = set(range(start, end + 1, step))
    crop = None
    w, h = info.width, info.height
    if shape:
        from .reframe import crop_path, crop_size

        w, h = crop_size(info.width, info.height, shape)
        crop = crop_path(project, start, end, shape)
    scale = min(1.0, GIF_WIDTH / w)
    size = (max(2, int(w * scale)), max(2, int(h * scale)))
    see_through = project.background.mode == "transparent"
    look = _Look(project, matter, kept)
    edges = replace(project.edges, temporal=0.0)
    cancel = cancel or threading.Event()
    frames = []
    reader = project.reader()
    try:
        for idx, frame in reader.iter_frames(start, end):
            if cancel.is_set():
                rep.cancelled = True
                break
            if idx not in wanted:
                continue
            original = frame
            frame, alpha = look.apply(frame, refine_alpha(
                union([project.cache.get(o, idx) for o in kept], project.work_size), frame, edges))
            background = None if see_through else look.background(idx, original)
            img = frame if see_through else compose(frame, alpha, background)
            if crop is not None:
                x, y = crop[idx - start]
                img, alpha = img[y:y + h, x:x + w], alpha[y:y + h, x:x + w]
            img = cv2.resize(np.ascontiguousarray(img), size, interpolation=cv2.INTER_AREA)
            q = Image.fromarray(img).quantize(colors=255 if see_through else 256, method=Image.Quantize.MEDIANCUT,
                                               dither=Image.Dither.FLOYDSTEINBERG)
            if see_through:
                a = cv2.resize(alpha, size, interpolation=cv2.INTER_AREA)
                idxs = np.array(q)
                idxs[a < 0.5] = 255
                pal = (q.getpalette() or [])[:765]
                q = Image.fromarray(idxs, "P")
                q.putpalette(pal + [0] * (768 - len(pal)))
            frames.append(q)
            rep.frames += 1
            if on_progress:
                on_progress(idx - start + 1, end - start + 1)
    finally:
        reader.close()
        look.close()
    if frames and not rep.cancelled:
        # GIF delays are whole hundredths of a second: spread the rounding so
        # the GIF lasts as long as the clip (70, 70, 60... ms for 15 fps).
        ticks = [round(k * 100 * step / info.fps) for k in range(len(frames) + 1)]
        durations = [10 * max(2, b - a) for a, b in zip(ticks, ticks[1:])]
        extra = {"transparency": 255, "disposal": 2} if see_through else {}
        frames[0].save(out_path, save_all=True, append_images=frames[1:], loop=0, optimize=False,
                       duration=durations, **extra)
    if (end - start + 1) / info.fps > 20:
        rep.warnings.append("a GIF this long is a big file: an MP4 is usually better")
    rep.seconds = time.perf_counter() - t0
    return rep

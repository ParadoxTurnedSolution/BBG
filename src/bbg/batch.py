"""Removing the background from many videos at once (a folder, or a list).

For each video: open its project (or start one), look for each typed phrase
(on the first frame, then a few later ones if nothing is there yet), track,
and save next to the video or into an output folder. A video that fails is
reported and the rest carry on. BBG's window (File > Remove background from
a folder) and `bbg-cli batch` both use this.
"""

from __future__ import annotations

import threading
import traceback
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from .composite import BackgroundSettings
from .export import check_format, export
from .fileio import unique_path
from .project import Project
from .selection import Selection
from .tracking import Tracker
from .video.writer import FORMATS

VIDEO_EXTS = (".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm")
SEARCH_AT = (0.0, 0.25, 0.5, 0.75)  # where to look for the phrases, as fractions of the clip


@dataclass
class BatchItem:
    video: str
    status: str = "waiting"  # waiting | done | nothing found | failed | cancelled
    output: str | None = None
    message: str = ""
    objects: int = 0
    seconds: float = 0.0


# progress(index, count, video name, stage, done, total); stage: "finding" | "tracking" | "saving"
BatchProgress = Callable[[int, int, str, str, int, int], None]


def videos_in(folder: str | Path) -> list[Path]:
    """The videos directly in a folder (not BBG's own results), sorted by name."""
    out = []
    for p in sorted(Path(folder).iterdir(), key=lambda p: p.name.lower()):
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS and "(no background" not in p.stem \
                and "(objects removed" not in p.stem:
            out.append(p)
    return out


def output_path(video: Path, fmt: str, out_dir: str | Path | None, mode: str = "keep") -> Path:
    ext = ".gif" if fmt == "gif" else FORMATS[fmt].ext
    folder = Path(out_dir) if out_dir else video.parent
    what = "objects removed" if mode == "remove" else "no background"
    return unique_path(folder / f"{video.stem} ({what}){ext}")


def run_batch(videos: list[str | Path], phrases: list[str], fmt: str, background: BackgroundSettings,
              backend, out_dir: str | Path | None = None, progress: BatchProgress | None = None,
              cancel: threading.Event | None = None, backend_name: str | None = None,
              mode: str = "keep") -> list[BatchItem]:
    """mode "keep": keep what the phrases find; "remove": remove it and keep the rest."""
    import time

    cancel = cancel or threading.Event()
    phrases = [p.strip() for p in phrases if p.strip()]
    if not phrases:
        raise ValueError("say what to keep: at least one phrase")
    items = [BatchItem(str(v)) for v in videos]
    for i, item in enumerate(items):
        if cancel.is_set():
            item.status = "cancelled"
            continue
        video = Path(item.video)
        t0 = time.perf_counter()

        def report(stage: str, done: int = 0, total: int = 0):
            if progress:
                progress(i, len(items), video.name, stage, done, total)

        try:
            report("finding")
            root = video.with_suffix(".bbg")
            p = Project.open(root) if (root / "project.json").exists() else Project.create(root, video)
            if backend_name:
                p.backend = backend_name
            p.background = replace(background)
            p.mode = mode
            check_format(p, fmt)
            if not p.objects:
                sel = Selection(p, backend)
                try:
                    n = p.info.n_frames
                    for frac in SEARCH_AT:
                        frame = min(n - 1, int(frac * n))
                        for phrase in phrases:
                            sel.find(frame, phrase)
                        if p.objects or cancel.is_set():
                            break
                finally:
                    sel.close()
                p.save()
            item.objects = len(p.objects)
            if not p.objects:
                item.status = "nothing found"
                item.message = f"no {' or '.join(repr(ph) for ph in phrases)} in it"
                continue
            tracker = Tracker(p, backend, cancel=cancel,
                              on_progress=lambda pr: report("tracking", pr.done, pr.total))
            if tracker.run().cancelled:
                item.status = "cancelled"
                p.save()
                continue
            p.save()
            out = output_path(video, fmt, out_dir, mode)
            rep = export(p, str(out), fmt, cancel=cancel,
                         on_progress=lambda d, t: report("saving", d, t))
            item.output = str(out)
            item.status = "cancelled" if rep.cancelled else "done"
            item.message = "; ".join(rep.warnings)
        except Exception as e:  # report it, and carry on with the next video
            traceback.print_exc()
            item.status = "failed"
            item.message = f"{type(e).__name__}: {e}"
        finally:
            item.seconds = time.perf_counter() - t0
    return items

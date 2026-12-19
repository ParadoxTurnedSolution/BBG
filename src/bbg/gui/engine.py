"""The GUI's worker: owns the model and does every slow thing off the UI thread.

Requests arrive as (operation, args) on a queued signal and run one at a time,
in order, on the engine's thread. Results come back on `finished`, errors on
`failed`. Cancelling (tracking, export) is a threading.Event the UI sets
directly.
"""

from __future__ import annotations

import threading
import time
import traceback
from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal, Slot

from ..backends import create_backend
from ..export import export
from ..project import Project
from ..selection import Selection
from ..tracking import Tracker, TrackReport, plan


@dataclass
class FinishReport:
    """Remove background: the tracking it needed (if any), then the export."""

    track: TrackReport | None
    export: object | None  # ExportReport; None if tracking was cancelled

    @property
    def cancelled(self) -> bool:
        return self.export is None or self.export.cancelled


class Engine(QObject):
    progress = Signal(str, int, int, float)  # op, done, total, fps
    finished = Signal(str, object)  # op, result
    failed = Signal(str, str)  # op, message
    needs_login = Signal(str)  # the model download needs a Hugging Face sign-in; model name
    frame_written = Signal(int)
    batch_progress = Signal(int, int, str, str, int, int)  # index, count, video, stage, done, total

    def __init__(self):
        super().__init__()
        self.project: Project | None = None
        self.backend = None
        self.backend_name: str | None = None
        self.sel: Selection | None = None
        self.cancel = threading.Event()
        self.matter = None  # bbg.matting.Matter, loaded when soft edges are first used
        self._eraser = None  # (key, bbg.erase.EraseFill) for the window's preview

    @Slot(str, object)
    def handle(self, op: str, args) -> None:
        try:
            result = getattr(self, f"op_{op}")(*args)
        except Exception as e:  # report, never kill the thread
            traceback.print_exc()
            self.failed.emit(op, f"{type(e).__name__}: {e}")
            return
        self.finished.emit(op, result)

    # -- setup --------------------------------------------------------------

    def op_open(self, project: Project):
        if self.sel is not None:
            self.sel.close()
            self.sel = None
        self.project = project
        return project

    def op_load(self, name: str):
        if self.backend is not None and self.backend_name == name:
            return name
        if self.backend is not None:
            self.backend.unload()
        if self.sel is not None:
            self.sel.close()
            self.sel = None
        be = create_backend(name)
        be.load()
        self.backend, self.backend_name = be, name
        return name

    def op_download(self, backend: str):
        from ..backends import is_access_error, sam3_module

        m = sam3_module(backend)
        t0, start, last = time.perf_counter(), [None], [0.0]

        def prog(done: int, total: int):  # in MB, a few times a second
            now = time.perf_counter()
            if start[0] is None:
                start[0] = done  # a resumed download: count speed from here
            if now - last[0] < 0.25 and done < total:
                return
            last[0] = now
            mb = 1 << 20
            speed = (done - start[0]) / mb / (now - t0) if now > t0 else 0.0
            self.progress.emit("download", done // mb, max(1, total // mb), speed)

        try:
            return m.download(m.MODEL_ID, progress=prog)
        except Exception as e:
            if is_access_error(e):
                self.needs_login.emit(m.MODEL_NAME)
                return None
            raise

    def op_login(self, token: str):
        from ..backends import hf_login

        hf_login(token)
        return True

    def _selection(self) -> Selection:
        if self.backend is None:
            self.op_load(self.project.backend)
        if self.sel is None:
            self.sel = Selection(self.project, self.backend)
        return self.sel

    # -- prompts ------------------------------------------------------------

    def op_find(self, frame: int, phrase: str):
        made = self._selection().find(frame, phrase)
        self.project.save()
        return [o.id for o in made]

    def op_click(self, frame: int, x: float, y: float, positive: bool, obj_id):
        obj = self._selection().click(frame, x, y, positive, obj_id)
        self.project.save()
        return obj.id if obj is not None else None

    def op_box(self, frame: int, box, obj_id):
        obj = self._selection().box(frame, box, obj_id)
        self.project.save()
        return obj.id

    def op_similar(self, frame: int, box):
        made = self._selection().similar(frame, box)
        self.project.save()
        return [o.id for o in made]

    def op_delete(self, obj_id: int):
        self.project.remove_object(obj_id)
        if self.sel is not None:
            self.sel.forget_clicks(obj_id)
        self.project.save()
        return obj_id

    def op_merge(self, src: int, dst: int):
        self.project.merge_objects(src, dst)
        if self.sel is not None:
            self.sel.forget_clicks(src)
            self.sel.forget_clicks(dst)
        self.project.save()
        return dst

    def op_clear_keyframe(self, frame: int, obj_id: int):
        """Undo a correction: drop the object's keyframe on this frame."""
        if len(self.project.anchor_frames(obj_id)) <= 1:
            raise ValueError("an object needs at least one keyframe; delete it instead")
        self.project.remove_anchor(frame, obj_id)
        if self.sel is not None:
            self.sel.forget_clicks(obj_id)
        self.project.save()
        return obj_id

    def op_restore(self, snap):
        """Undo or redo: put a snapshot back (bbg.undo)."""
        from ..undo import restore

        restore(self.project, snap)
        if self.sel is not None:
            self.sel.forget_clicks()
        self.project.save()
        return snap.label

    def _matter(self):
        from .. import matting

        if self.matter is None and matting.available() and matting.model_cached():
            self.matter = matting.Matter().load()
        return self.matter

    def op_matting_download(self):
        from .. import matting

        return matting.download()

    def op_matte_preview(self, frame: int, version: int, rgb, alpha):
        """Soft edges for the frame on screen, at preview size."""
        from ..matting import estimate_foreground

        m = self._matter()
        if m is None:
            return frame, version, None, None
        soft = m.refine(rgb, alpha)
        return frame, version, soft, estimate_foreground(rgb, soft)

    def op_erase_preview(self, frame: int, version: int, rgb):
        """The frame on screen with the removed objects erased, at preview size."""
        from ..erase import EraseFill

        p = self.project
        picked = [o.id for o in p.objects.values() if o.keep]
        key = (id(p), version, tuple(picked))
        if self._eraser is None or self._eraser[0] != key:
            if self._eraser is not None:
                self._eraser[1].close()
            self._eraser = (key, EraseFill(p, picked, window=20, step=4, long_side=max(p.work_size)))
        return frame, version, self._eraser[1].background(frame, rgb)

    def op_save(self):
        self.project.save()
        return str(self.project.root)

    # -- long jobs ------------------------------------------------------------

    def op_track(self):
        self.cancel.clear()
        return self._track()

    def op_export(self, path: str, fmt: str):
        self.cancel.clear()
        return self._export(path, fmt)

    def op_finish(self, path: str, fmt: str, shape: str | None = None, max_mb: float | None = None) -> FinishReport:
        """Remove background in one go: track whatever isn't yet, then export."""
        self.cancel.clear()
        tracked = self._track() if plan(self.project) else None
        if self.cancel.is_set():
            return FinishReport(tracked, None)
        self.project.save()
        return FinishReport(tracked, self._export(path, fmt, shape, max_mb))

    def op_batch(self, name: str, videos, phrases, fmt: str, background, out_dir, download: bool,
                 mode: str = "keep"):
        """A folder of videos (bbg.batch), with the model this window uses."""
        from ..batch import run_batch

        self.cancel.clear()
        if download:
            from ..backends import sam3_module

            m = sam3_module(name)
            n = len(videos)
            m.download(m.MODEL_ID, progress=lambda d, t: self.batch_progress.emit(
                0, n, "", "downloading the model", d >> 20, max(1, t >> 20)))
        self.op_load(name)
        return run_batch(videos, phrases, fmt, background, self.backend, out_dir,
                         progress=self.batch_progress.emit, cancel=self.cancel, backend_name=name, mode=mode)

    def _track(self) -> TrackReport:
        if self.backend is None:
            self.op_load(self.project.backend)
        if self.sel is not None:
            self.sel.forget_clicks()

        def prog(p):
            self.progress.emit("track", p.done, p.total, p.fps)

        tracker = Tracker(self.project, self.backend, on_progress=prog, cancel=self.cancel,
                          on_frame=self.frame_written.emit)
        return tracker.run()

    def _export(self, path: str, fmt: str, shape: str | None = None, max_mb: float | None = None):
        t0 = time.perf_counter()

        def prog(done, total):
            dt = time.perf_counter() - t0
            self.progress.emit("export", done, total, done / dt if dt > 0 else 0.0)

        matter = self._matter() if self.project.edges.hair else None
        return export(self.project, path, fmt, on_progress=prog, cancel=self.cancel, matter=matter,
                      shape=shape, max_mb=max_mb)

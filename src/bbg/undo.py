"""Undo and redo for the edits made while choosing what to keep.

A `Snapshot` holds what a selection edit can change: the objects (names,
ticks), their keyframes and keyframe masks, the typed phrases, the marks,
which keyframe wrote each frame, and each object's per-frame mask scores and
areas (a few numbers per frame, not the masks). `restore` puts a snapshot
back. Frames whose masks changed since it was taken get their keyframe mask
back, or, if they were tracked, are forgotten so the next Track redoes them:
undoing a click re-tracks only around it; undoing a delete brings the object
back with its keyframes, and the next Track fills in the rest.

The window keeps the history only until the next tracking run: tracking
rewrites masks on every frame, and keeping copies of those would cost far
more than redoing them.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

import cv2
import numpy as np

from .project import Project, TrackedObject


@dataclass
class Snapshot:
    label: str  # what the edit after it did: "Find 'dog'", "Delete", ...
    objects: list[dict]
    anchors: dict[int, dict[int, str]]
    anchor_png: dict[tuple[int, int], bytes]
    phrases: list[str]
    next_id: int
    trim: tuple[int, int] | None
    owner_tables: dict[int, list[str]]
    written: dict[int, np.ndarray]
    scores: dict[int, np.ndarray]
    areas: dict[int, np.ndarray]


def _anchor_path(p: Project, frame: int, oid: int):
    return p.root / "anchors" / f"{frame:06d}_{oid}.png"


def snapshot(p: Project, label: str = "") -> Snapshot:
    pngs = {}
    for frame, objs in p.anchors.items():
        for oid in objs:
            path = _anchor_path(p, frame, oid)
            if path.exists():
                pngs[(frame, oid)] = path.read_bytes()
    ids = list(p.objects)
    return Snapshot(label, [o.to_dict() for o in p.objects.values()], copy.deepcopy(p.anchors), pngs,
                    list(p.phrases), p._next_id, p.trim, copy.deepcopy(p.owner_tables),
                    {oid: p.written(oid).copy() for oid in ids},
                    {oid: p.cache.scores(oid) for oid in ids}, {oid: p.cache.areas(oid) for oid in ids})


def _same(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return (a == b) | (np.isnan(a) & np.isnan(b))


def restore(p: Project, snap: Snapshot) -> None:
    old_ids = {d["id"] for d in snap.objects}
    for oid in [o for o in p.objects if o not in old_ids]:  # made since: gone again
        p.remove_object(oid)
    current = {(f, oid) for f, objs in p.anchors.items() for oid in objs}
    for frame, oid in current - set(snap.anchor_png):
        _anchor_path(p, frame, oid).unlink(missing_ok=True)
    for (frame, oid), data in snap.anchor_png.items():
        path = _anchor_path(p, frame, oid)
        if not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)

    p.objects = {d["id"]: TrackedObject.from_dict(d) for d in snap.objects}
    p.anchors = copy.deepcopy(snap.anchors)
    p.phrases = list(snap.phrases)
    p._next_id = snap.next_id
    p.trim = snap.trim
    p.owner_tables = copy.deepcopy(snap.owner_tables)
    p._written = {oid: arr.copy() for oid, arr in snap.written.items()}

    # Masks that changed since the snapshot.
    for oid in old_ids:
        old_s, old_a = snap.scores[oid], snap.areas[oid]
        changed = ~(_same(old_s, p.cache.scores(oid)) & _same(old_a, p.cache.areas(oid)))
        keyframes = {f for f, objs in snap.anchors.items() if oid in objs}
        for f in np.nonzero(changed)[0]:
            f = int(f)
            if f in keyframes:
                mask = cv2.imdecode(np.frombuffer(snap.anchor_png[(f, oid)], np.uint8), cv2.IMREAD_GRAYSCALE)
                p.cache.put(oid, f, mask, float(old_s[f]) if not np.isnan(old_s[f]) else 1.0)
            else:
                p.cache.clear(oid, f, f)
                p.written(oid)[f] = -1

"""Undo and redo (bbg.undo): what comes back, and what needs tracking again."""

import numpy as np

from bbg.selection import Selection
from bbg.tracking import Tracker, plan
from bbg.undo import restore, snapshot


def _tracked(p, be):
    sel = Selection(p, be)
    ball = sel.find(0, "ball")[0]
    box = sel.find(0, "box")[0]
    sel.close()
    Tracker(p, be).run()
    assert plan(p) == []
    return ball, box


def _masks(p, oid):
    return [None if p.cache.get(oid, f) is None else p.cache.get(oid, f).copy() for f in range(p.info.n_frames)]


def test_undo_delete_brings_it_back(project, backend):
    p = project
    ball, box = _tracked(p, backend)
    before = _masks(p, box.id)
    snap = snapshot(p, "Delete")
    p.remove_object(box.id)
    assert box.id not in p.objects and "box" not in p.phrases
    restore(p, snap)
    assert p.objects[box.id].label == box.label and "box" in p.phrases
    assert p.anchor_frames(box.id) == [0] and np.array_equal(p.cache.get(box.id, 0), before[0])
    # Its tracked masks went with it: the next Track redoes them, and nothing else.
    jobs = plan(p)
    assert jobs and all(j.objects == [box.id] for j in jobs)
    Tracker(p, backend).run()
    after = _masks(p, box.id)
    assert all(a is not None for a in after)
    assert np.mean([np.array_equal(a, b) for a, b in zip(after, before)]) > 0.9


def test_undo_a_correction_retracks_only_around_it(project, backend):
    p = project
    ball, box = _tracked(p, backend)
    before = _masks(p, ball.id)
    keys = p.anchor_frames(ball.id)  # tracking may have added some (re-detection)
    f = next(f for f in range(10, 50) if f not in keys and before[f] is not None and (before[f] > 127).any())
    snap = snapshot(p, "Click")
    sel = Selection(p, backend)
    ys, xs = np.nonzero(before[f] > 127)
    sel.click(f, float(xs.mean()), float(ys.mean()), True, ball.id)  # a new keyframe on frame f
    sel.close()
    assert p.anchor_frames(ball.id) == sorted(keys + [f])
    restore(p, snap)
    assert p.anchor_frames(ball.id) == keys
    # Only frame f was rewritten by the click: only it is tracked again.
    assert p.written(ball.id)[f] == -1 and p.cache.get(ball.id, f) is None
    others = [g for g in range(p.info.n_frames) if g != f]
    assert all((p.written(ball.id)[g] >= 0) == (before[g] is not None) for g in others)
    jobs = plan(p)
    assert jobs and all(j.objects == [ball.id] for j in jobs)
    Tracker(p, backend).run()
    assert np.array_equal(p.cache.get(ball.id, f), before[f])


def test_undo_merge_keeps_both_and_redo(project, backend):
    p = project
    ball, box = _tracked(p, backend)
    snap = snapshot(p, "Merge")
    p.merge_objects(box.id, ball.id)
    merged = snapshot(p, "Merge")  # what redo would put back
    restore(p, snap)
    assert set(p.objects) == {ball.id, box.id} and p.anchor_frames(box.id) == [0]
    restore(p, merged)  # redo
    assert set(p.objects) == {ball.id}


def test_undo_ticks_names_and_marks(project, backend):
    p = project
    ball, box = _tracked(p, backend)
    label = ball.label
    snap = snapshot(p, "Untick")
    p.objects[ball.id].keep = False
    p.objects[ball.id].label = "red thing"
    p.set_trim(10, 20)
    restore(p, snap)
    assert p.objects[ball.id].keep and p.objects[ball.id].label == label and p.trim is None
    assert plan(p) == []  # nothing about the masks changed

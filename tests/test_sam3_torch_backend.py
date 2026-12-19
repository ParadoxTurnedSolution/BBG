"""The PyTorch SAM 3 backend against transformers' real model code, random weights.

Checks the plumbing (shapes, coordinate scaling, object order, bounded session
memory, the tracker loop), not segmentation quality: that needs the real
weights. Fast enough for the normal suite (a small model on the CPU).
"""

import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("torchvision")
pytest.importorskip("transformers.models.sam3_video")


@pytest.fixture(scope="module")
def backend():
    from sam3_torch_tiny import tiny_backend

    return tiny_backend()


def _masks(h, w):
    a = np.zeros((h, w), np.float32); a[40:140, 60:220] = 1
    b = np.zeros((h, w), np.float32); b[200:330, 350:600] = 1
    c = np.zeros((h, w), np.float32); c[30:120, 450:620] = 1
    return a, b, c


def _iou(p, m):
    p, m = p > 0.5, m > 0.5
    return (p & m).sum() / max(1, (p | m).sum())


def _frame(backend, seed=0):
    rgb = (np.random.default_rng(seed).random((360, 640, 3)) * 255).astype(np.uint8)
    return backend.encode(rgb)


def test_detect_points_exemplar(backend):
    f = _frame(backend)
    det = backend.detect_text(f, "dog", threshold=0.0)
    assert det.masks.shape[1:] == (360, 640) and det.boxes.shape == (len(det), 4)
    r = backend.segment_points(f, np.array([[320.0, 180.0]]), np.array([1]))
    assert r.prob.shape == (360, 640) and 0.0 <= r.score <= 1.0
    r2 = backend.segment_points(f, np.array([[320.0, 180.0], [100.0, 50.0]]), np.array([1, 0]), prev=r.prob)
    assert r2.prob.shape == (360, 640)
    ex = backend.detect_exemplar(f, (100, 50, 300, 200), threshold=0.0)
    assert ex.label == "similar" and ex.masks.shape[1:] == (360, 640)


def test_session_order_and_bounded_memory(backend):
    f = _frame(backend, 1)
    a, b, c = _masks(360, 640)
    session, first = backend.start_session(f, {"a": a, "b": b})
    assert list(first) == ["a", "b"]
    # The conditioning frame passes the masks through: each result is its own mask.
    assert _iou(first["a"].prob, a) > 0.9 and _iou(first["b"].prob, b) > 0.9
    for _ in range(3):
        assert set(session.step(f)) == {"a", "b"}
    added = session.add_objects(f, {"c": c})
    assert list(added) == ["c"] and _iou(added["c"].prob, c) > 0.9
    for _ in range(session.lookback + 4):
        out = session.step(f)
    assert set(out) == {"a", "b", "c"}
    for per_obj in session.s.output_dict_per_obj.values():
        assert len(per_obj["non_cond_frame_outputs"]) <= session.lookback + 1
    assert len(session.s.processed_frames) <= 1


def test_tracker_end_to_end(backend, tmp_path):
    from bbg.project import Project
    from bbg.synthetic import make_clip
    from bbg.tracking import Tracker, plan

    clip = make_clip(tmp_path / "c.mp4", n_frames=6, audio=False)
    p = Project.create(tmp_path / "c.bbg", clip)
    a, b, _ = _masks(*p.work_size[::-1])
    o1, o2 = p.add_object("a"), p.add_object("b")
    p.set_anchor(2, o1.id, a)
    p.set_anchor(2, o2.id, b)
    p.phrases = ["dog"]
    p.track.redetect_every = 2
    p.track.detect_threshold = 1.01  # random weights: don't invent new objects
    rep = Tracker(p, backend).run()
    assert not rep.cancelled and rep.frames == 6 + 1  # the keyframe counts in both jobs
    assert plan(p) == []
    for o in (o1, o2):
        assert all(p.cache.has(o.id, i) for i in range(6))

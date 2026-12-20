"""Soft edges (bbg.matting): the trimap, foreground colours, and the model
plumbing with a tiny random ViTMatte (real weights: checked by hand)."""

import numpy as np
import pytest

from bbg import matting


def _disc(h=120, w=160, r=40):
    y, x = np.mgrid[0:h, 0:w]
    d = np.hypot(x - w / 2, y - h / 2)
    return np.clip((r - d) / 6 + 0.5, 0, 1).astype(np.float32)  # a soft-edged disc


def test_trimap():
    a = _disc()
    t = matting.trimap(a, 5)
    assert set(np.unique(t)) == {0, 128, 255}
    assert t[60, 80] == 255 and t[0, 0] == 0  # centre sure, corner sure-not
    ring = t == 128
    assert ring.any() and np.all((a[ring] > 0.01) | (a[ring] < 0.99))
    assert matting.band_width(1080, 1920) == 15 and matting.band_width(100, 100) == 3


def test_foreground_colours_remove_the_halo():
    a = _disc()
    red, blue = np.array([220, 30, 30], np.float32), np.array([20, 40, 230], np.float32)
    seen = (a[..., None] * red + (1 - a[..., None]) * blue).astype(np.uint8)  # edge pixels mix both
    fg = matting.estimate_foreground(seen, a)
    edge = (a > 0.2) & (a < 0.8)
    before = np.abs(seen[edge].astype(float) - red).mean()
    after = np.abs(fg[edge].astype(float) - red).mean()
    assert after < 0.5 * before  # the old background's colour is mostly gone
    assert np.array_equal(fg[a >= 0.999], seen[a >= 0.999]) and fg.dtype == np.uint8
    deep = matting.estimate_foreground(seen.astype(np.uint16) * 257, a)
    assert deep.dtype == np.uint16


@pytest.fixture
def tiny_matter():
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    from matting_tiny import make_tiny_matter

    return make_tiny_matter()


def test_refine_changes_only_the_unsure_band(tiny_matter):
    a = (_disc() > 0.5).astype(np.float32)  # hard edges, as SAM gives
    rgb = (np.random.default_rng(0).random(a.shape + (3,)) * 255).astype(np.uint8)
    soft = tiny_matter.refine(rgb, a)
    t = matting.trimap(a, matting.band_width(*a.shape))
    assert soft.shape == a.shape and soft.dtype == np.float32
    assert np.array_equal(soft[t != 128], a[t != 128])  # sure parts untouched
    assert 0 <= soft.min() and soft.max() <= 1
    assert np.array_equal(tiny_matter.refine(rgb, np.zeros_like(a)), np.zeros_like(a))  # nothing kept: as is


def test_export_with_soft_edges(project, backend, tmp_path, tiny_matter):
    from bbg.export import export
    from bbg.selection import Selection
    from bbg.tracking import Tracker

    sel = Selection(project, backend)
    sel.find(0, "ball")
    sel.close()
    project.set_trim(0, 9)
    Tracker(project, backend).run()
    project.edges.hair = True
    rep = export(project, str(tmp_path / "soft.mov"), "prores4444", matter=tiny_matter)
    assert rep.frames == 10 and not rep.warnings


def test_soft_edges_in_remove_mode(project, backend, tmp_path, tiny_matter):
    from bbg.export import export
    from bbg.selection import Selection
    from bbg.tracking import Tracker

    sel = Selection(project, backend)
    sel.find(0, "ball")
    sel.close()
    project.set_trim(0, 5)
    Tracker(project, backend).run()
    project.edges.hair = True
    project.mode = "remove"
    project.background.mode = "erase"
    rep = export(project, str(tmp_path / "gone.mp4"), "h264", matter=tiny_matter)
    assert rep.frames == 6 and not rep.warnings

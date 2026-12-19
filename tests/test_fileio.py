"""Paths with non-ASCII characters, and files that are briefly locked.

Both are Windows problems (OpenCV can't open such paths there; Windows won't
replace a file another thread has open). On Linux and macOS these pass either
way; the Windows CI job is where they matter.
"""

import os
import shutil

import numpy as np
import pytest

from bbg import fileio


def test_unicode_paths_end_to_end(clip, tmp_path, backend):
    from bbg.export import export
    from bbg.project import Project
    from bbg.selection import Selection
    from bbg.tracking import Tracker

    folder = tmp_path / "Vidéos de Zoë" / "日本語"
    folder.mkdir(parents=True)
    video = folder / "clip ñ.mp4"
    shutil.copy(clip[0], video)
    p = Project.create(folder / "clip ñ.bbg", video)
    sel = Selection(p, backend)
    assert sel.find(0, "ball")
    sel.close()
    Tracker(p, backend).run()
    q = Project.open(p.root)
    oid = next(iter(q.objects))
    assert q.cache.get(oid, 10) is not None and q.anchor_mask(0, oid).max() == 255
    bg = folder / "fond é.png"
    fileio.imwrite(bg, np.full((20, 30, 3), 200, np.uint8))
    q.background.mode = "image"
    q.background.image_path = str(bg)
    rep = export(q, str(folder / "sortie é"), "png")
    assert rep.frames == 60 and len(list((folder / "sortie é").glob("*.png"))) == 60


def test_imread_missing_and_roundtrip(tmp_path):
    assert fileio.imread(tmp_path / "nope.png") is None
    img = (np.arange(48, dtype=np.uint8).reshape(4, 4, 3))
    fileio.imwrite(tmp_path / "ü.png", img)
    assert np.array_equal(fileio.imread(tmp_path / "ü.png"), img)


def test_replace_retries_while_locked(tmp_path, monkeypatch):
    src, dst = tmp_path / "a", tmp_path / "b"
    src.write_text("new")
    dst.write_text("old")
    real = os.replace
    calls = {"n": 0}

    def flaky(a, b):
        calls["n"] += 1
        if calls["n"] < 4:
            raise PermissionError("in use")
        real(a, b)

    monkeypatch.setattr(fileio.os, "replace", flaky)
    fileio.replace(src, dst)
    assert dst.read_text() == "new" and calls["n"] == 4

    monkeypatch.setattr(fileio.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError("stuck")))
    with pytest.raises(PermissionError):
        fileio.replace(src, dst, attempts=3)

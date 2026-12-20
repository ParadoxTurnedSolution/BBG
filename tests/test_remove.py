"""Remove mode: the picked objects go, everything else stays; erasing fills in
what was behind them from other frames."""

import av
import cv2
import numpy as np

from bbg.erase import EraseFill
from bbg.export import check_format, export
from bbg.project import Project
from bbg.selection import Selection
from bbg.synthetic import background
from bbg.tracking import Tracker
from bbg.video.reader import VideoReader


def _picked_ball(p, be):
    sel = Selection(p, be)
    ball = sel.find(0, "ball")[0]
    sel.close()
    Tracker(p, be).run()
    p.mode = "remove"
    return ball


def test_erase_fills_from_other_frames(project, backend, clip):
    p = project
    ball = _picked_ball(p, backend)
    truth = background((p.info.width, p.info.height))
    eraser = EraseFill(p, [ball.id])
    with VideoReader(str(clip[0])) as r:
        for f in (10, 30):
            frame = r.frame(f)
            gt = cv2.imread(str(clip[1] / "ball" / f"{f:06d}.png"), cv2.IMREAD_GRAYSCALE) > 127
            if not gt.any():
                continue
            out = eraser.background(f, frame).astype(np.float32)
            err = np.abs(out[gt] - truth[gt]).mean()
            painted = cv2.inpaint(frame, cv2.dilate(gt.astype(np.uint8) * 255, np.ones((9, 9), np.uint8)), 5,
                                  cv2.INPAINT_TELEA).astype(np.float32)
            assert err < 8, err  # the real background, give or take compression
            assert err < 0.5 * np.abs(painted[gt] - truth[gt]).mean()  # far better than painting it in
            assert np.array_equal(out[~eraser._hole(f, eraser.full)], frame[~eraser._hole(f, eraser.full)])
    eraser.close()


def test_remove_with_a_hole_and_erased(project, backend, tmp_path):
    p = project
    ball = _picked_ball(p, backend)
    out = tmp_path / "hole.mov"
    rep = export(p, str(out), "prores4444")  # transparent: a see-through hole where the ball was
    assert rep.frames == p.info.n_frames and not rep.warnings
    with av.open(str(out)) as c:
        for i, fr in enumerate(c.decode(video=0)):
            if i == 10:
                a = fr.to_ndarray(format="rgba")[..., 3]
                m = cv2.resize(p.cache.get(ball.id, 10), (a.shape[1], a.shape[0])) > 127
                assert a[m].mean() < 40 and a[~m].mean() > 230
                break
    p.background.mode = "erase"
    check_format(p, "h264")  # erased counts as a background
    rep = export(p, str(tmp_path / "gone.mp4"), "h264")
    assert rep.frames == p.info.n_frames and not rep.warnings
    p.save()
    assert Project.open(p.root).mode == "remove"


def test_nothing_picked(project, tmp_path):
    project.mode = "remove"
    project.background.mode = "erase"
    rep = export(project, str(tmp_path / "same.mp4"), "h264")
    assert rep.warnings == ["nothing is picked to remove: the video is unchanged"]


def test_cli_remove_and_erase(clip, tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    proj = tmp_path / "c.bbg"
    run = lambda *args: subprocess.run([sys.executable, "-m", "bbg.cli", *args], capture_output=True,  # noqa: E731
                                       text=True, env=env, cwd=root)
    r = run("track", str(clip[0]), "--project", str(proj), "--phrase", "ball", "--backend", "synthetic")
    assert r.returncode == 0, r.stderr
    out = tmp_path / "gone.mp4"
    r = run("export", str(proj), str(out), "--format", "h264", "--mode", "remove", "--background", "erase")
    assert r.returncode == 0, r.stderr
    assert out.stat().st_size > 0 and Project.open(proj).mode == "remove"

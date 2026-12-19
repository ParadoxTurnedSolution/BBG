"""Social media sizes: a crop that follows what's kept (bbg.reframe), a file
size limit, and GIFs."""

import av
import numpy as np
from PIL import Image

from bbg.export import export
from bbg.reframe import bitrate_for, crop_path, crop_size
from bbg.selection import Selection
from bbg.tracking import Tracker


def _ball(p, be):
    sel = Selection(p, be)
    sel.find(0, "ball")
    sel.close()
    Tracker(p, be).run()
    for o in p.objects.values():
        o.keep = True
    return p


def test_crop_size():
    assert crop_size(1920, 1080, "9:16") == (606, 1080)
    assert crop_size(1920, 1080, "1:1") == (1080, 1080)
    assert crop_size(1920, 1080, "4:5") == (864, 1080)
    assert crop_size(1080, 1920, "9:16") == (1080, 1920)  # already that shape
    assert crop_size(1080, 1920, "1:1") == (1080, 1080)


def test_crop_follows_smoothly(project, backend):
    p = _ball(project, backend)
    W, H = p.info.width, p.info.height
    cw, ch = crop_size(W, H, "9:16")
    path = crop_path(p, 0, p.info.n_frames - 1, "9:16")
    xs = np.array([x for x, _ in path])
    assert len(path) == p.info.n_frames and all(0 <= x <= W - cw and y == 0 for x, y in path)
    assert xs.max() - xs.min() > 20  # it moves with the ball
    assert np.abs(np.diff(xs)).max() < cw / 8  # and glides
    # The ball stays in the crop where it is visible.
    for f in (5, 30, 50):
        m = p.cache.get(next(iter(p.objects)), f)
        if m is not None and (m > 127).any():
            cx = np.nonzero(m > 127)[1].mean() * W / p.work_size[0]
            assert path[f][0] <= cx <= path[f][0] + cw


def test_vertical_export_under_a_size(project, backend, tmp_path):
    p = _ball(project, backend)
    p.background.mode = "blur"
    out = tmp_path / "reel.mp4"
    rep = export(p, str(out), "h264", shape="9:16", max_mb=0.25)
    assert rep.frames == p.info.n_frames and not rep.warnings
    with av.open(str(out)) as c:
        v = c.streams.video[0]
        assert (v.codec_context.width, v.codec_context.height) == crop_size(p.info.width, p.info.height, "9:16")
    assert out.stat().st_size <= 0.25e6 * 1.25
    assert bitrate_for(25, 60, True) == int((25e6 * 8 * 0.92 - 128_000 * 60) / 60)


def test_gif(project, backend, tmp_path):
    p = _ball(project, backend)
    out = tmp_path / "loop.gif"
    rep = export(p, str(out), "gif")  # transparent background: a see-through GIF
    assert rep.frames == len(range(0, p.info.n_frames, 2))  # 30 fps -> 15
    # Each frame's delay, from the file itself (Graphic Control Extensions).
    data = out.read_bytes()
    delays, i = [], data.find(b"\x21\xf9\x04")
    while i >= 0:
        delays.append(int.from_bytes(data[i + 4:i + 6], "little"))
        i = data.find(b"\x21\xf9\x04", i + 8)
    assert len(delays) == rep.frames and abs(sum(delays) * 10 - 2000) <= 10  # as long as the 2 s clip
    with Image.open(out) as g:
        assert g.size[0] <= 480 and g.info.get("transparency") == 255
        for i in (0, 5):
            g.seek(i)
            alpha = np.array(g.convert("RGBA"))[..., 3]
            assert 0.5 < (alpha == 0).mean() < 1.0  # mostly see-through: only the ball is kept
    p.background.mode = "colour"
    out2 = tmp_path / "square.gif"
    export(p, str(out2), "gif", shape="1:1")
    with Image.open(out2) as g:
        assert g.size[0] == g.size[1] and "transparency" not in g.info

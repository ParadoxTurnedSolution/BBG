"""A folder of videos at once (bbg.batch and `bbg-cli batch`), with the
synthetic backend: found, not found, broken, results next to the videos or
in a folder, cancelling."""

import json
import subprocess
import sys
import threading
from pathlib import Path

from bbg.batch import output_path, run_batch, videos_in
from bbg.composite import BackgroundSettings
from bbg.synthetic import make_clip

ROOT = Path(__file__).resolve().parents[1]


def _folder(tmp_path):
    d = tmp_path / "clips"
    d.mkdir()
    make_clip(d / "a.mp4", n_frames=24)
    make_clip(d / "b.mp4", n_frames=24)
    (d / "broken.mov").write_bytes(b"not a video")
    (d / "notes.txt").write_text("not a video either")
    return d


def test_videos_in_skips_other_files_and_results(tmp_path):
    d = _folder(tmp_path)
    (d / "a (no background).mp4").write_bytes(b"")
    assert [p.name for p in videos_in(d)] == ["a.mp4", "b.mp4", "broken.mov"]


def test_batch_runs_every_video_and_carries_on(tmp_path, backend):
    d = _folder(tmp_path)
    seen = []
    items = run_batch(videos_in(d), ["ball"], "h264", BackgroundSettings("blur"), backend,
                      progress=lambda i, n, name, stage, done, total: seen.append((i, stage)),
                      backend_name="synthetic")
    by = {Path(it.video).name: it for it in items}
    assert by["a.mp4"].status == "done" and by["b.mp4"].status == "done"
    assert Path(by["a.mp4"].output) == d / "a (no background).mp4" and Path(by["a.mp4"].output).stat().st_size > 0
    assert by["broken.mov"].status == "failed" and by["broken.mov"].message
    assert {(0, "finding"), (0, "tracking"), (0, "saving"), (1, "saving")} <= set(seen)
    # Again: the projects are reused, and the results don't overwrite the first ones.
    again = run_batch([d / "a.mp4"], ["ball"], "h264", BackgroundSettings("blur"), backend)
    assert Path(again[0].output) == d / "a (no background) 2.mp4"


def test_batch_nothing_found_and_out_folder(tmp_path, backend):
    d = _folder(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    items = run_batch([d / "a.mp4"], ["unicorn"], "prores4444", BackgroundSettings("transparent"), backend,
                      out_dir=out)
    assert items[0].status == "nothing found" and "unicorn" in items[0].message
    items = run_batch([d / "a.mp4"], ["box"], "prores4444", BackgroundSettings("transparent"), backend,
                      out_dir=out)
    assert items[0].status == "done" and Path(items[0].output).parent == out
    assert output_path(d / "a.mp4", "webm", None) == d / "a (no background).webm"


def test_batch_cancel(tmp_path, backend):
    d = _folder(tmp_path)
    cancel = threading.Event()
    cancel.set()
    items = run_batch(videos_in(d), ["ball"], "h264", BackgroundSettings("blur"), backend, cancel=cancel)
    assert {it.status for it in items} == {"cancelled"}


def test_cli_batch(tmp_path):
    d = _folder(tmp_path)
    report = tmp_path / "report.json"
    r = subprocess.run([sys.executable, "-m", "bbg.cli", "batch", str(d), "--phrase", "ball", "--backend",
                        "synthetic", "--report", str(report)], capture_output=True, text=True, cwd=ROOT,
                       env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 1  # broken.mov failed; the others are done
    statuses = {Path(it["video"]).name: it["status"] for it in json.loads(report.read_text())}
    assert statuses == {"a.mp4": "done", "b.mp4": "done", "broken.mov": "failed"}


def test_batch_remove_mode(tmp_path, backend):
    d = _folder(tmp_path)
    items = run_batch([d / "a.mp4"], ["ball"], "h264", BackgroundSettings("erase"), backend, mode="remove")
    assert items[0].status == "done", items[0].message
    assert Path(items[0].output) == d / "a (objects removed).mp4"
    assert [p.name for p in videos_in(d)] == ["a.mp4", "b.mp4", "broken.mov"]  # results aren't inputs
    gif = run_batch([d / "b.mp4"], ["ball"], "gif", BackgroundSettings("transparent"), backend, mode="remove")
    assert gif[0].status == "done" and gif[0].output.endswith("b (objects removed).gif")


def test_cli_batch_remove(tmp_path):
    d = _folder(tmp_path)
    r = subprocess.run([sys.executable, "-m", "bbg.cli", "batch", str(d / "a.mp4"), "--phrase", "ball",
                        "--remove", "--backend", "synthetic"], capture_output=True, text=True, cwd=ROOT,
                       env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 0, r.stderr
    assert (d / "a (objects removed).mp4").stat().st_size > 0

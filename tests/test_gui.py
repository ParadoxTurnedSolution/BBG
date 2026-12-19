"""The GUI, offscreen, driven end to end with the synthetic backend."""

import os
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

pytestmark = pytest.mark.gui


def _wait(app, win, timeout=60.0):
    t0 = time.monotonic()
    while win.busy is not None:
        app.processEvents()
        time.sleep(0.01)
        assert time.monotonic() - t0 < timeout, f"stuck in {win.busy}"
    app.processEvents()


@pytest.fixture(scope="module")
def app():
    from bbg.gui.app import make_application

    return QApplication.instance() or make_application([])


@pytest.fixture
def no_dialogs(monkeypatch):
    """Modal dialogs would block an offscreen run forever."""
    from PySide6.QtWidgets import QMessageBox

    def fail(_parent, title, text, *a, **k):
        raise AssertionError(f"{title}: {text}")

    monkeypatch.setattr(QMessageBox, "warning", staticmethod(fail))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.No))


def test_select_track_export(app, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from bbg.gui.main_window import MainWindow
    from bbg.project import Project
    from bbg.synthetic import make_clip

    # Modal dialogs would block an offscreen run forever.
    def fail(_parent, title, text, *a, **k):
        raise AssertionError(f"{title}: {text}")

    monkeypatch.setattr(QMessageBox, "warning", staticmethod(fail))
    monkeypatch.setattr(QMessageBox, "information", staticmethod(lambda *a, **k: None))

    clip = make_clip(tmp_path / "clip.mp4", n_frames=40)
    win = MainWindow(backend="synthetic")
    win.resize(1200, 760)
    win.show()
    win.load_project(Project.create(tmp_path / "clip.bbg", clip))
    _wait(app, win)

    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)
    assert [o.label for o in win.project.objects.values()] == ["ball 1"]

    # Click the box (centre of frame 0 at work size 640×360 is ~ (544, 180)).
    win.new_button.setChecked(True)
    win._on_click(544, 180, True)
    _wait(app, win)
    assert len(win.project.objects) == 2

    win.project.phrases.append("dog")
    win.track()
    _wait(app, win, timeout=120)
    labels = [o.label for o in win.project.objects.values()]
    assert any(l.startswith("dog") for l in labels), labels
    assert win.timeline.rows and win.timeline.n == 40

    for mode in ("overlay", "matte", "result"):
        win._set_view(mode)
        win.show_frame(30)
        assert win.preview().shape[:2] == (360, 640)
    shot = tmp_path / "gui.png"
    win.grab().save(str(shot))
    assert shot.stat().st_size > 10_000

    out = tmp_path / "out.mov"
    win._start_busy("export", "Exporting…", progress=True)
    win._req("export", str(out), "prores4444")
    _wait(app, win, timeout=120)
    assert out.exists() and out.stat().st_size > 0
    win.close()


def _window(app, tmp_path, n_frames=30):
    from bbg.gui.main_window import MainWindow
    from bbg.synthetic import make_clip

    clip = make_clip(tmp_path / "clip.mp4", n_frames=n_frames)
    win = MainWindow(backend="synthetic")
    win.resize(1200, 760)
    win.show()
    return win, clip


def test_welcome_drop_and_guide(app, tmp_path, no_dialogs):
    """Starts on the welcome screen; dropping a video opens it; the hint says what's next."""
    from PySide6.QtCore import QMimeData, QPointF, QUrl, Qt
    from PySide6.QtGui import QDropEvent

    from bbg.gui.simple import settings

    settings().remove("recent_project")
    win, clip = _window(app, tmp_path)
    assert win.pages.currentWidget() is win.welcome
    assert not win.welcome.continue_button.isVisible()  # nothing opened before

    other = tmp_path / "notes.txt"
    other.write_text("not a video")
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(other)), QUrl.fromLocalFile(str(clip))])
    win.dropEvent(QDropEvent(QPointF(20, 20), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
    for _ in range(5):
        app.processEvents()
    _wait(app, win)
    assert win.project is not None and Path(win.project.video_path) == clip
    assert win.pages.currentIndex() == 1
    assert "Step 1" in win.guide.text()

    win.find_edit.setText("unicorn")
    win._on_find()
    _wait(app, win)
    assert "Couldn't find 'unicorn'" in win.statusBar().currentMessage()

    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)
    assert "Step 2" in win.guide.text()
    win.close()

    # Next time, the welcome screen offers to carry on.
    from bbg.gui.simple import WelcomePage

    w = WelcomePage()
    assert w.continue_button.text() == "Or carry on with clip.mp4"


def test_remove_background_tracks_and_saves(app, tmp_path, no_dialogs, monkeypatch):
    """One button: nothing tracked yet, so it tracks, then saves, then says where."""
    from PySide6.QtWidgets import QDialog

    from bbg.gui.main_window import MainWindow
    from bbg.gui.simple import SaveDialog
    from bbg.project import Project

    win, clip = _window(app, tmp_path)
    win.load_project(Project.create(tmp_path / "clip.bbg", clip))
    _wait(app, win)
    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)

    chosen = {}

    def exec_(dialog):
        dialog.radios["edit"].setChecked(True)
        chosen["path"] = dialog.path.text()
        dialog.apply()
        return QDialog.Accepted

    monkeypatch.setattr(SaveDialog, "exec", exec_)
    done = []
    monkeypatch.setattr(MainWindow, "_show_done", lambda self, report: done.append(report))
    win.remove_background()
    assert win._progress_dialog is not None and win.busy == "finish"
    _wait(app, win, timeout=120)
    assert win._progress_dialog is None
    assert chosen["path"].endswith("clip (no background).mov")
    [report] = done
    assert Path(report.path).stat().st_size > 0 and report.frames == 30
    assert report.untracked_frames == 0 and not report.warnings
    assert win.view_mode == "result" and win.view_buttons["result"].isChecked()
    assert win.project.background.mode == "transparent"
    win.close()


def test_save_dialog_choices(app, tmp_path, project):
    from bbg.gui.simple import SaveDialog, settings, unique_path

    settings().setValue("save_purpose", "edit")
    d = SaveDialog(None, project)
    stem = Path(project.video_path).stem
    assert d.purpose() == "edit"  # remembers the last choice
    d.radios["share"].setChecked(True)
    assert d.format() in ("h264", "hevc")
    assert d.path.text().endswith(f"{stem} (no background).mp4")
    assert d.bg.mode == "blur"  # a transparent project can't be an MP4: blurred by default
    d.apply()
    assert project.background.mode == "blur"
    d.radios["web"].setChecked(True)
    assert d.format() == "webm" and d.path.text().endswith(".webm")
    d.apply()
    assert project.background.mode == "transparent"

    taken = tmp_path / "out.mp4"
    taken.write_bytes(b"x")
    assert unique_path(taken) == tmp_path / "out 2.mp4"


def test_finish_cancelled_while_tracking(project, backend):
    """Cancelling during the tracking step saves nothing."""
    import threading

    from bbg.gui.engine import Engine
    from bbg.selection import Selection

    Selection(project, backend).find(0, "ball")

    class AlwaysSet(threading.Event):
        def clear(self):
            pass

    e = Engine()
    e.op_open(project)
    e.backend, e.backend_name = backend, "synthetic"
    e.cancel = AlwaysSet()
    e.cancel.set()
    r = e.op_finish(str(Path(project.root).parent / "out.mov"), "prores4444")
    assert r.export is None and r.cancelled and r.track.cancelled


def test_file_open_event_waits_for_the_window(app):
    """macOS: a video dropped on the Dock icon can arrive before the window exists."""
    from PySide6.QtGui import QFileOpenEvent

    if not hasattr(app, "deliver_to"):
        pytest.skip("another test module made the QApplication")
    got = []
    app._target = None
    app.event(QFileOpenEvent("/videos/one.mov"))
    app.event(QFileOpenEvent("/videos/two.mov"))
    app.deliver_to(got.append)
    assert got == ["/videos/two.mov"]
    app.event(QFileOpenEvent("/videos/three.mov"))
    assert got == ["/videos/two.mov", "/videos/three.mov"]
    app._target = None

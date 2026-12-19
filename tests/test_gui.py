"""The GUI, offscreen, driven end to end with the synthetic backend."""

import os
import time
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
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

    # The estimate and the marked part are shown.
    project.set_trim(5, 24)
    d = SaveDialog(None, project, note="This will take about 3 minutes.")
    assert d.note.text() == ("Only the part between the start and end marks is used (frames 6–25). "
                             "This will take about 3 minutes.")
    project.set_trim(None, None)
    assert SaveDialog(None, project, note="X").note.text() == "X"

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


def test_marks_estimate_and_notification(app, tmp_path, no_dialogs, monkeypatch):
    """Start and end marks; an estimate once the speed is known; a notification after long jobs."""
    from bbg.gui import main_window
    from bbg.gui.main_window import MainWindow
    from bbg.gui.simple import settings
    from bbg.project import Project

    for key in settings().allKeys():
        if key.startswith("speed/"):
            settings().remove(key)
    win, clip = _window(app, tmp_path, n_frames=40)
    win.load_project(Project.create(tmp_path / "clip.bbg", clip))
    _wait(app, win)
    assert not win.use_all_button.isVisible() and win.trim_label.text() == ""

    win.show_frame(10)
    win.mark_start()
    win.show_frame(29)
    win.mark_end()
    _wait(app, win)
    assert win.project.trim == (10, 29) and win.timeline.trim == (10, 29)
    assert "20 frames" in win.trim_label.text() and win.use_all_button.isVisible()
    assert Project.open(win.project.root).trim == (10, 29)

    win.show_frame(0)  # a keyframe before the marked part: tracked through to it
    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)
    assert win.project.objects
    # Nothing measured yet: no guess, but what will happen.
    assert "measures how fast" in win._estimate_text()

    notified = []
    monkeypatch.setattr(main_window, "LONG_JOB", 0.0)
    monkeypatch.setattr(MainWindow, "notify_done", lambda self, title, text: notified.append(title))
    win.track()
    _wait(app, win, timeout=120)
    assert notified == ["BBG has finished tracking"]
    # Measured now; nothing left to track, so only saving is estimated.
    assert win._estimate_text().startswith("This will take ")
    win.clear_trim()
    _wait(app, win)
    assert win.project.trim is None and not win.use_all_button.isVisible()
    assert win._estimate_text().startswith("This will take ")  # frames 30-39 still to track, at the known speed
    win.close()


def test_speed_descriptions():
    from bbg.gui.speed import describe

    assert describe(None) == "" and describe(20) == "under a minute"
    assert describe(60) == "about 1 minute" and describe(600) == "about 10 minutes"
    assert describe(2 * 3600 + 15 * 60) == "about 2 hours 15 minutes" and describe(3600 * 2) == "about 2 hours"


def test_folder_from_the_welcome_screen(app, tmp_path, no_dialogs, monkeypatch):
    from PySide6.QtWidgets import QDialog

    from bbg.gui.main_window import MainWindow
    from bbg.gui.simple import BatchDialog
    from bbg.synthetic import make_clip

    d = tmp_path / "clips"
    d.mkdir()
    make_clip(d / "one.mp4", n_frames=20)
    make_clip(d / "two.mp4", n_frames=20)
    win = MainWindow(backend="synthetic")
    win.show()
    assert win.pages.currentWidget() is win.welcome and win.welcome.folder_button.isVisibleTo(win)

    def exec_(dialog):
        dialog.folder.setText(str(d))
        assert dialog.count.text() == "2 videos found" and not dialog.ok.isEnabled()
        dialog.keep.setText("ball, box")
        assert dialog.ok.isEnabled() and "2 videos, 40 frames in all" in dialog.note.text()
        return QDialog.Accepted

    monkeypatch.setattr(BatchDialog, "exec", exec_)
    shown = []
    monkeypatch.setattr(MainWindow, "_show_batch_done", lambda self, items: shown.append(items))
    win.welcome.folder_button.click()
    assert win.busy == "batch" and win._progress_dialog is not None
    _wait(app, win, timeout=120)
    [items] = shown
    assert [it.status for it in items] == ["done", "done"]
    assert sorted(p.name for p in d.glob("*(no background)*")) == ["one (no background).mp4",
                                                                   "two (no background).mp4"]
    assert win.project is None and win._progress_dialog is None
    win.close()


def test_photo_in_the_window(app, tmp_path, no_dialogs, monkeypatch):
    import cv2
    from PIL import Image
    from PySide6.QtCore import QMimeData, QPointF, QUrl, Qt
    from PySide6.QtGui import QDropEvent
    from PySide6.QtWidgets import QDialog

    from bbg.gui.main_window import MainWindow
    from bbg.gui.simple import PhotoSaveDialog
    from bbg.synthetic import make_clip
    from bbg.video.reader import VideoReader

    clip = make_clip(tmp_path / "clip.mp4", n_frames=5)
    with VideoReader(str(clip)) as r:
        Image.fromarray(r.frame(0)).save(tmp_path / "photo.jpg", quality=95)
    win = MainWindow(backend="synthetic")
    win.show()
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(tmp_path / "photo.jpg"))])
    win.dropEvent(QDropEvent(QPointF(20, 20), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier))
    for _ in range(5):
        app.processEvents()
    _wait(app, win)
    assert win.project.is_photo and win.project.root.name == "photo.jpg.bbg"
    assert not win.transport_bar.isVisible() and not win.timeline.isVisible()
    assert not win.a_track.isEnabled()

    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)

    def exec_(dialog):
        assert dialog.path.text().endswith("photo (no background).png")
        dialog.apply()
        return QDialog.Accepted

    monkeypatch.setattr(PhotoSaveDialog, "exec", exec_)
    done = []
    monkeypatch.setattr(MainWindow, "_show_done", lambda self, report: done.append(report))
    win.remove_background()
    _wait(app, win, timeout=60)
    [rep] = done
    rgba = cv2.imread(rep.path, cv2.IMREAD_UNCHANGED)
    assert rgba.shape[2] == 4 and 0 < (rgba[..., 3] > 127).mean() < 0.5
    win.close()


def test_undo_and_redo_in_the_window(app, tmp_path, no_dialogs):
    from bbg.project import Project

    win, clip = _window(app, tmp_path, n_frames=20)
    win.load_project(Project.create(tmp_path / "clip.bbg", clip))
    _wait(app, win)
    assert not win.a_undo.isEnabled() and not win.a_redo.isEnabled()

    for word in ("ball", "box"):
        win.find_edit.setText(word)
        win._on_find()
        _wait(app, win)
    win.find_edit.setText("unicorn")  # finds nothing: nothing to undo
    win._on_find()
    _wait(app, win)
    labels = lambda: sorted(o.label for o in win.project.objects.values())  # noqa: E731
    assert labels() == ["ball 1", "box 1"] and win.a_undo.text() == "Undo Find 'box'"

    win.undo()
    _wait(app, win)
    assert labels() == ["ball 1"] and win.a_redo.text() == "Redo Find 'box'"
    win.redo()
    _wait(app, win)
    assert labels() == ["ball 1", "box 1"]

    win.selected = next(o.id for o in win.project.objects.values() if o.label == "box 1")
    win._delete_selected()
    _wait(app, win)
    assert labels() == ["ball 1"]
    win.a_undo.trigger()  # Ctrl+Z
    _wait(app, win)
    assert labels() == ["ball 1", "box 1"] and "Track again" in win.statusBar().currentMessage()

    item = win.objects.item(0)
    item.setCheckState(Qt.Unchecked)  # untick
    assert win.a_undo.text().startswith("Undo Untick")
    win.undo()
    _wait(app, win)
    assert all(o.keep for o in win.project.objects.values())
    assert win.objects.item(0).checkState() == Qt.Checked

    win.track()  # tracking ends the history
    _wait(app, win, timeout=120)
    assert not win.a_undo.isEnabled() and win.a_undo.text() == "Undo"
    win.close()


def test_soft_edges_option(app, tmp_path, no_dialogs, monkeypatch):
    from bbg import matting
    from bbg.project import Project

    win, clip = _window(app, tmp_path, n_frames=10)
    win.load_project(Project.create(tmp_path / "clip.bbg", clip))
    _wait(app, win)
    if not matting.available():  # the Mac build, or a machine without PyTorch
        assert not win.hair.isEnabled() and "PyTorch" in win.hair.toolTip()
        win.close()
        return
    from matting_tiny import make_tiny_matter

    win.engine.matter = make_tiny_matter()
    monkeypatch.setattr(matting, "model_cached", lambda: True)
    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)
    win.hair.setChecked(True)
    assert win.project.edges.hair
    win._select_view("result")
    win.render()
    import time

    t0 = time.monotonic()
    while (win.frame, win._mask_version) not in win._matte_cache and time.monotonic() - t0 < 30:
        app.processEvents()
        time.sleep(0.02)
    assert (win.frame, win._mask_version) in win._matte_cache
    win.close()


def test_save_dialog_shape_size_and_gif(app, tmp_path, project):
    from bbg.gui.simple import SaveDialog

    d = SaveDialog(None, project)
    d.radios["share"].setChecked(True)
    d.shape.setCurrentIndex(d.shape.findData("9:16"))
    d.size.setCurrentIndex(d.size.findData(25))
    assert d.options() == {"shape": "9:16", "max_mb": 25}
    d.radios["gif"].setChecked(True)
    assert d.format() == "gif" and d.path.text().endswith(".gif")
    assert d.options() == {"shape": "9:16", "max_mb": None} and not d.size.isEnabled()
    d.radios["edit"].setChecked(True)
    assert d.options() == {"shape": None, "max_mb": None} and not d.shape.isEnabled()


def test_remove_mode_in_the_window(app, tmp_path, no_dialogs, monkeypatch):
    import time

    from PySide6.QtWidgets import QDialog

    from bbg.gui.main_window import MainWindow
    from bbg.gui.simple import SaveDialog
    from bbg.project import Project

    win, clip = _window(app, tmp_path, n_frames=20)
    win.load_project(Project.create(tmp_path / "clip.bbg", clip))
    _wait(app, win)
    win.mode_remove.setChecked(True)
    _wait(app, win)
    assert win.project.mode == "remove" and win.remove_button.text() == "Remove objects…"
    assert win.find_box.title() == "What do you want to remove?" and "remove" in win.guide.text()
    assert Project.open(win.project.root).mode == "remove"

    win.find_edit.setText("ball")
    win._on_find()
    _wait(app, win)
    win.project.background.mode = "erase"
    win._select_view("result")
    win.render()
    t0 = time.monotonic()
    while (win.frame, win._mask_version) not in win._erase_cache and time.monotonic() - t0 < 30:
        app.processEvents()
        time.sleep(0.02)
    assert (win.frame, win._mask_version) in win._erase_cache

    chosen = {}

    def exec_(dialog):
        chosen["bg"] = dialog.bg.mode
        chosen["text"] = [c[1] for c in dialog.choices][0]
        dialog.radios["share"].setChecked(True)
        dialog.apply()
        return QDialog.Accepted

    monkeypatch.setattr(SaveDialog, "exec", exec_)
    done = []
    monkeypatch.setattr(MainWindow, "_show_done", lambda self, report: done.append(report))
    win.remove_background()
    _wait(app, win, timeout=120)
    assert chosen == {"bg": "erase", "text": "Erased: filled in from the rest of the video"}
    [rep] = done
    assert rep.frames == 20 and not rep.warnings and rep.path.endswith(".mp4")

    win.mode_keep.setChecked(True)  # back: erase isn't a keep-mode background
    _wait(app, win)
    assert win.project.mode == "keep" and win.project.background.mode == "blur"
    assert win.remove_button.text() == "Remove background…"
    win.close()

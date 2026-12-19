"""BBG's main window (layout as sketched in SCOPE.md §2).

Kept simple on purpose: a welcome screen until a video is open (drag one in,
or press the one big button), a line above the picture that says what to do
next, and one button, Remove background…, that tracks whatever needs it and
saves the video. Everything else is under More options.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np
from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QMenu, QMessageBox, QProgressBar, QProgressDialog, QPushButton, QRadioButton,
    QSlider, QSplitter, QStackedWidget, QStatusBar, QToolBar, QToolButton, QVBoxLayout, QWidget,
)

from ..composite import MODES, BackgroundSettings, BackgroundSource, compose, overlay, union
from ..export import check_format
from ..masks.refine import feather, grow_shrink
from ..project import Project
from ..tracking import find_flags
from ..video.image import is_photo, open_media
from ..video.reader import VideoReader
from ..video.writer import available_formats
from .app import log_path
from .engine import Engine
from .simple import (
    IMAGE_FILTER, MEDIA_FILTER, PRIMARY_STYLE, REVEAL, VIDEO_FILTER, PhotoSaveDialog, SaveDialog,
    WelcomePage, first_openable,
    last_folder, open_file, remember_folder, reveal, settings,
)
from .timeline import Timeline
from .viewer import Viewer, to_qimage

ALT = "⌥ Option" if sys.platform == "darwin" else "Alt"
LONG_JOB = 30.0  # seconds: longer jobs end with a notification
UNDO_STEPS = 30


def plan_needed(project) -> bool:
    from ..tracking import plan

    return bool(plan(project))
HOW_TO = (
    "<b>1. Choose a video.</b> Drag it onto BBG's window, or press Choose a video.<br><br>"
    "<b>2. Say what to keep.</b> Type it in the box on the right (person, dog, red car…) "
    "and press Find. Or click on it in the picture: each click adds a bit, "
    f"{ALT}-click takes a bit away, and dragging a box picks everything inside it. "
    "Only ticked objects are kept.<br><br>"
    "<b>3. Press Remove background…</b>, say what the video is for, and BBG does the rest: "
    "it follows what you chose through the whole video and saves the result.<br><br>"
    "To check the whole video first, press ▶ Track, then play it. Where something "
    "goes wrong, click on that frame to fix it and Track again: BBG re-tracks from there."
)


def checkerboard(w: int, h: int, cell: int = 12) -> np.ndarray:
    y, x = np.mgrid[0:h, 0:w]
    on = ((x // cell + y // cell) % 2).astype(bool)
    out = np.empty((h, w, 3), np.uint8)
    out[on], out[~on] = 200, 150
    return out


def swatch(colour, size: int = 12) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(QColor(*colour))
    return QIcon(pm)


class ExportDialog(QDialog):
    """Every format, for people who know what they want (Other formats…)."""

    def __init__(self, parent, project: Project):
        super().__init__(parent)
        self.setWindowTitle("Save in another format")
        self.formats = available_formats()
        lay = QFormLayout(self)
        self.fmt = QComboBox()
        for f in self.formats:
            self.fmt.addItem(f.title, f.key)
        lay.addRow("Format", self.fmt)
        row = QHBoxLayout()
        self.path = QLineEdit()
        browse = QPushButton("Choose…")
        browse.clicked.connect(self._browse)
        row.addWidget(self.path)
        row.addWidget(browse)
        lay.addRow("Save to", row)
        self.note = QLabel()
        self.note.setWordWrap(True)
        lay.addRow(self.note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addRow(buttons)
        self.project = project
        self.fmt.currentIndexChanged.connect(self._update)
        self._update()

    def _spec(self):
        return self.formats[self.fmt.currentIndex()]

    def _update(self):
        spec = self._spec()
        stem = Path(self.project.video_path)
        self.path.setText(str(stem.with_name(stem.stem + f"_bbg_{spec.key}{spec.ext}")))
        try:
            check_format(self.project, spec.key)
            self.note.setText("")
        except ValueError as e:
            self.note.setText(f"⚠ {e}")

    def _browse(self):
        spec = self._spec()
        if spec.ext:
            p, _ = QFileDialog.getSaveFileName(self, "Export", self.path.text(), f"*{spec.ext}")
        else:
            p = QFileDialog.getExistingDirectory(self, "Export PNG frames to")
        if p:
            self.path.setText(p)

    def _accept(self):
        try:
            check_format(self.project, self._spec().key)
        except ValueError as e:
            QMessageBox.warning(self, "Export", str(e))
            return
        self.accept()

    def result_args(self) -> tuple[str, str]:
        return self.path.text(), self._spec().key


class MainWindow(QMainWindow):
    request = Signal(str, object)
    update_checked = Signal(object, bool)  # update.Latest or None, asked by the user?
    setup_downloaded = Signal(object, str)  # path or None, error

    def __init__(self, backend: str | None = None):
        super().__init__()
        self.setWindowTitle("BBG — Background Be Gone")
        self.resize(1280, 800)
        self.setAcceptDrops(True)
        self.backend_override = backend
        self.project: Project | None = None
        self.reader: VideoReader | None = None
        self.frame = 0
        self.selected: int | None = None
        self.view_mode = "overlay"
        self.busy: str | None = None
        self.model_ready = False
        self._rgb = None
        self._bg_source = None
        self._checker = None
        self._play_iter = None
        self._last_timeline = 0.0
        self._progress_dialog: QProgressDialog | None = None
        self._finish_name = ""
        self._finish_tracks = False
        self._busy_t0 = time.monotonic()
        self._tray = None
        self._undo: list = []
        self._redo: list = []
        self._mask_version = 0
        self._matte_cache: dict = {}
        self._matte_pending = False
        self._matte_next = None
        self._erase_cache: dict = {}
        self._erase_pending = False
        self._erase_next = None
        self._history_message = ""

        self.engine = Engine()
        self.thread = QThread(self)
        self.engine.moveToThread(self.thread)
        self.request.connect(self.engine.handle)
        self.engine.finished.connect(self._on_finished)
        self.engine.failed.connect(self._on_failed)
        self.engine.progress.connect(self._on_progress)
        self.engine.frame_written.connect(self._on_frame_written)
        self.engine.needs_login.connect(self._on_needs_login)
        self.engine.batch_progress.connect(self._on_batch_progress)
        self.update_checked.connect(self._on_update_checked)
        self.setup_downloaded.connect(self._on_setup_downloaded)
        self.thread.start()

        self._build()
        self._play_timer = QTimer(self)
        self._play_timer.timeout.connect(self._play_tick)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.timeout.connect(self._refresh_timeline)
        self._set_enabled()

    # -- layout ---------------------------------------------------------------

    def _build(self):
        def action(text, slot, shortcut=None, menu=None, tip=None):
            a = QAction(text, self)
            a.triggered.connect(slot)
            if shortcut:
                a.setShortcut(QKeySequence(shortcut))
            if tip:
                a.setToolTip(tip)
                a.setStatusTip(tip)
            if menu is not None:
                menu.addAction(a)
            self.addAction(a)  # shortcuts work wherever the focus is
            return a

        file_menu = self.menuBar().addMenu("&File")
        self.a_open = action("Open video…", self.choose_video, "Ctrl+O", file_menu)
        self.a_open_project = action("Open project…", self.choose_project, "Ctrl+Shift+O", file_menu)
        self.a_save = action("Save project", lambda: self._req("save"), "Ctrl+S", file_menu)
        file_menu.addSeparator()
        self.a_remove = action("Remove background…", self.remove_background, "Ctrl+E", file_menu)
        self.a_export = action("Save in another format…", self.export, "Ctrl+Shift+E", file_menu)
        self.a_batch = action("Remove background from a folder…", self.batch_folder, None, file_menu)
        file_menu.addSeparator()
        quit_action = action("Quit", self.close, "Ctrl+Q", file_menu)
        quit_action.setMenuRole(QAction.QuitRole)
        edit_menu = self.menuBar().addMenu("&Edit")
        self.a_undo = action("Undo", self.undo, QKeySequence.Undo, edit_menu)
        self.a_redo = action("Redo", self.redo, QKeySequence.Redo, edit_menu)
        help_menu = self.menuBar().addMenu("&Help")
        action("How to use BBG", self.show_help, "F1", help_menu)
        action("Show BBG's log file", self.show_log, None, help_menu)
        help_menu.addSeparator()
        self.a_update = action("Check for updates…", lambda: self.check_updates(manual=True), None, help_menu)

        tb = QToolBar("Main")
        tb.setMovable(False)
        tb.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.addToolBar(tb)
        tb.addAction(self.a_open)
        tb.addSeparator()
        self.a_track = action("▶ Track", self.track, "Ctrl+T",
                              tip="Follow what you chose through the whole video, to check it "
                                  "before saving (Remove background does this for you)")
        tb.addAction(self.a_track)
        self.a_cancel = action("Cancel", self.cancel_job, "Esc")
        tb.addAction(self.a_cancel)

        self.pages = QStackedWidget()
        self.welcome = WelcomePage()
        self.welcome.open_clicked.connect(self.choose_video)
        self.welcome.continue_clicked.connect(self.open_path)
        self.welcome.folder_clicked.connect(self.batch_folder)
        self.pages.addWidget(self.welcome)

        editor = QWidget()
        root = QVBoxLayout(editor)
        root.setContentsMargins(6, 6, 6, 6)
        self.guide = QLabel()
        self.guide.setWordWrap(True)
        self.guide.setTextFormat(Qt.RichText)
        self.guide.setStyleSheet("background: #eef3fc; color: #1d2a3a; border-radius: 6px; "
                                 "padding: 8px 12px; font-size: 14px")
        root.addWidget(self.guide)
        split = QSplitter(Qt.Horizontal)
        self.viewer = Viewer()
        self.viewer.clicked.connect(self._on_click)
        self.viewer.boxed.connect(self._on_box)
        split.addWidget(self.viewer)
        split.addWidget(self._side_panel())
        split.setStretchFactor(0, 1)
        split.setSizes([960, 320])
        root.addWidget(split, 1)

        transport = QHBoxLayout()
        for text, slot, tip in [("⚑◀", lambda: self._jump_flag(-1), "Previous flag"),
                                ("◀", lambda: self.step(-1), "Previous frame (←)"),
                                ("▶︎ Play", self.toggle_play, "Play / pause (Space)"),
                                ("▶", lambda: self.step(1), "Next frame (→)"),
                                ("▶⚑", lambda: self._jump_flag(1), "Next flag")]:
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            transport.addWidget(b)
            if text.startswith("▶︎"):
                self.play_button = b
        self.frame_label = QLabel("–")
        transport.addWidget(self.frame_label)
        transport.addStretch(1)
        for text, slot, tip in [("⟦ Start here", self.mark_start, "Use the video from this frame (I)"),
                                ("End here ⟧", self.mark_end, "Use the video up to this frame (O)"),
                                ("Use all", self.clear_trim, "Use the whole video")]:
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            transport.addWidget(b)
            if text == "Use all":
                self.use_all_button = b
        self.trim_label = QLabel("")
        self.trim_label.setStyleSheet("color: #b8860b")
        transport.addWidget(self.trim_label)
        self.flag_label = QLabel("")
        transport.addWidget(self.flag_label)
        self.transport_bar = QWidget()  # hidden for photos, with the timeline
        self.transport_bar.setLayout(transport)
        transport.setContentsMargins(0, 0, 0, 0)
        root.addWidget(self.transport_bar)
        self.timeline = Timeline()
        self.timeline.seek.connect(self.show_frame)
        root.addWidget(self.timeline)
        self.pages.addWidget(editor)
        self.setCentralWidget(self.pages)

        sb = QStatusBar()
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(260)
        self.progress.setVisible(False)
        self.eta = QLabel("")
        sb.addPermanentWidget(self.eta)
        sb.addPermanentWidget(self.progress)
        self.setStatusBar(sb)

    def _side_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(280)
        panel.setMaximumWidth(380)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(4, 0, 0, 0)

        # Keep what's picked (remove the background), or remove what's picked (keep the rest).
        mode_row = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        self.mode_keep = QRadioButton("Keep what I pick")
        self.mode_keep.setToolTip("Keep the objects you pick; the background goes")
        self.mode_remove = QRadioButton("Remove what I pick")
        self.mode_remove.setToolTip("Remove the objects you pick; everything else stays")
        self.mode_keep.setChecked(True)
        for rb in (self.mode_keep, self.mode_remove):
            rb.setStyleSheet("font-weight: bold")
            self.mode_group.addButton(rb)
            mode_row.addWidget(rb)
        mode_row.addStretch(1)
        self.mode_remove.toggled.connect(self._mode_changed)
        lay.addLayout(mode_row)

        find_box = QGroupBox("What do you want to keep?")
        self.find_box = find_box
        fl = QHBoxLayout(find_box)
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("Type it here: person, dog, red car…")
        self.find_edit.returnPressed.connect(self._on_find)
        self.find_button = QPushButton("Find")
        self.find_button.clicked.connect(self._on_find)
        fl.addWidget(self.find_edit)
        fl.addWidget(self.find_button)
        lay.addWidget(find_box)

        obj_box = QGroupBox("Kept objects (untick to drop one)")
        self.obj_box = obj_box
        ol = QVBoxLayout(obj_box)
        self.objects = QListWidget()
        self.objects.itemChanged.connect(self._on_item_changed)
        self.objects.currentItemChanged.connect(self._on_current_changed)
        ol.addWidget(self.objects)
        row = QHBoxLayout()
        self.new_button = QPushButton("+ New")
        self.new_button.setCheckable(True)
        self.new_button.setToolTip("The next click or box starts a new object")
        self.delete_button = QPushButton("Delete")
        self.delete_button.clicked.connect(self._delete_selected)
        self.more_objects = QToolButton()
        self.more_objects.setText("More")
        self.more_objects.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.more_objects)
        self.similar_action = menu.addAction("Find look-alikes (drag a box round one)")
        self.similar_action.setCheckable(True)
        self.similar_action.setToolTip("Drag a box round one example to add every look-alike")
        self.merge_action = menu.addAction("Merge into…", self._merge_selected)
        self.undo_key_action = menu.addAction("Undo the fix on this frame", self._clear_keyframe)
        self.more_objects.setMenu(menu)
        for b in (self.new_button, self.delete_button, self.more_objects):
            row.addWidget(b)
        ol.addLayout(row)
        hint = QLabel("Click = add · " f"{ALT}-click = take away · drag = box")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: gray; font-size: 11px")
        ol.addWidget(hint)
        lay.addWidget(obj_box, 1)

        view_row = QHBoxLayout()
        view_row.addWidget(QLabel("Show:"))
        self.view_group = QButtonGroup(self)
        self.view_buttons: dict[str, QRadioButton] = {}
        for i, (key, text, tip) in enumerate([
                ("overlay", "Selection", "What's kept, in colour"),
                ("result", "Result", "The finished picture, as it will be saved"),
                ("matte", "Matte", "Black and white: white is kept")]):
            rb = QRadioButton(text)
            rb.setToolTip(tip)
            rb.setChecked(i == 0)
            rb.toggled.connect(lambda on, k=key: on and self._set_view(k))
            self.view_group.addButton(rb)
            self.view_buttons[key] = rb
            view_row.addWidget(rb)
        view_row.addStretch(1)
        lay.addLayout(view_row)

        self.more_toggle = QToolButton()
        self.more_toggle.setText("More options")
        self.more_toggle.setCheckable(True)
        self.more_toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.more_toggle.setArrowType(Qt.RightArrow)
        self.more_toggle.setStyleSheet("QToolButton { border: none; }")
        self.more_toggle.toggled.connect(self._toggle_more)
        lay.addWidget(self.more_toggle)
        self.advanced = QWidget()
        al = QVBoxLayout(self.advanced)
        al.setContentsMargins(0, 0, 0, 0)

        q_box = QGroupBox("Tracking")
        ql = QFormLayout(q_box)
        self.quality = QComboBox()
        self.quality.addItem("Balanced", "balanced")
        self.quality.addItem("Fast", "fast")
        self.quality.currentIndexChanged.connect(self._quality_changed)
        ql.addRow("Quality", self.quality)
        al.addWidget(q_box)

        bg_box = QGroupBox("Background (for the Result view)")
        bl = QFormLayout(bg_box)
        self.bg_mode = QComboBox()
        for m in MODES:
            self.bg_mode.addItem(m.capitalize(), m)
        self.bg_mode.currentIndexChanged.connect(self._bg_changed)
        bl.addRow("Mode", self.bg_mode)
        self.bg_pick = QPushButton("Choose…")
        self.bg_pick.clicked.connect(self._bg_pick)
        bl.addRow("", self.bg_pick)
        al.addWidget(bg_box)

        edge_box = QGroupBox("Edges")
        el = QFormLayout(edge_box)
        self.grow = self._slider(-20, 20, 0, el, "Grow / shrink")
        self.feather = self._slider(0, 20, 2, el, "Feather")
        self.smooth = self._slider(0, 100, 30, el, "Smoothing")
        from PySide6.QtWidgets import QCheckBox

        from .. import matting

        self.hair = QCheckBox("Soft edges for hair and fur")
        if matting.available():
            self.hair.setToolTip("Works out how see-through each edge pixel is, for hair and fur. "
                                 f"Slower to save; downloads a small model ({matting.MODEL_SIZE}) once.")
        else:
            self.hair.setEnabled(False)
            self.hair.setToolTip("Needs PyTorch: available in BBG for Windows for now.")
        self.hair.toggled.connect(self._hair_toggled)
        el.addRow(self.hair)
        al.addWidget(edge_box)
        lay.addWidget(self.advanced)
        more = settings().value("more_options", False)
        self.more_toggle.setChecked(more in (True, "true"))
        self._toggle_more(self.more_toggle.isChecked())

        self.remove_button = QPushButton("Remove background…")
        self.remove_button.setStyleSheet(PRIMARY_STYLE + "QPushButton { font-size: 16px; padding: 12px; }")
        self.remove_button.setToolTip("Save the video without its background (Ctrl+E)")
        self.remove_button.clicked.connect(self.remove_background)
        lay.addSpacing(6)
        lay.addWidget(self.remove_button)
        return panel

    def _toggle_more(self, on: bool):
        self.advanced.setVisible(on)
        self.more_toggle.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        settings().setValue("more_options", bool(on))

    def _slider(self, lo, hi, value, form, label) -> QSlider:
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(value)
        s.valueChanged.connect(self._edges_changed)
        form.addRow(label, s)
        return s

    def show_log(self):
        if Path(log_path()).exists():
            reveal(log_path())
        else:
            QMessageBox.information(self, "BBG", "BBG is writing to the window it was started "
                                    f"from, so there is no log file ({log_path()}).")

    def show_help(self):
        box = QMessageBox(self)
        box.setWindowTitle("How to use BBG")
        box.setTextFormat(Qt.RichText)
        box.setText(HOW_TO)
        box.exec()

    # -- what to do next --------------------------------------------------------

    def _update_guide(self):
        p = self.project
        if p is None:
            return
        if self.busy == "download":
            text = ("Downloading the model BBG uses to recognise things (only this once). "
                    "The bar at the bottom right shows how long is left.")
        elif self.busy in ("load", "login"):
            text = "Getting BBG ready… The first time, this takes a few minutes."
        elif not self.model_ready and not p.backend == "synthetic" and self.busy is None and not p.objects:
            text = ("BBG needs its model to find things. Open the video again "
                    "(File → Open video…) to download it.")
        elif not p.objects:
            verb = "remove" if p.mode == "remove" else "keep"
            text = (f"<b>Step 1 of 2: what do you want to {verb}?</b> Type it in the box on the right "
                    "(for example <i>person</i>) and press Find, or click on it in the picture.")
        elif not any(o.keep for o in p.objects.values()):
            text = f"Tick at least one object on the right to {'remove' if p.mode == 'remove' else 'keep'} it."
        elif p.mode == "remove":
            text = ("<b>Step 2 of 2:</b> the coloured parts will be removed; everything else stays. Click to "
                    f"add a missed bit, {ALT}-click to take a bit away. When it looks right, press "
                    "<b>Remove objects…</b> (bottom right).")
        else:
            text = ("<b>Step 2 of 2:</b> the coloured parts are kept. Click to add a missed bit, "
                    f"{ALT}-click to take a bit away. When it looks right, press "
                    "<b>Remove background…</b> (bottom right).")
        self.guide.setText(text)

    # -- project ----------------------------------------------------------------

    def choose_video(self):
        if not self._can_open():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Choose a video or photo", last_folder(), MEDIA_FILTER)
        if path:
            remember_folder(path)
            self.open_video(path)

    def choose_project(self):
        if not self._can_open():
            return
        path = QFileDialog.getExistingDirectory(self, "Open project (.bbg folder)", last_folder())
        if path:
            self.open_path(path)

    def _can_open(self) -> bool:
        if self.busy is not None:
            QMessageBox.information(self, "BBG", "BBG is busy. Wait for it to finish, or press Cancel.")
            return False
        return True

    def open_path(self, path: str):
        """A video or a project folder: from a drop, the Dock, or the command line."""
        if not self._can_open():
            return
        p = Path(path)
        if (p / "project.json").exists():
            try:
                project = Project.open(p)
            except Exception as e:
                QMessageBox.warning(self, "BBG", f"Can't open {p.name}:\n{e}")
                return
            self.load_project(project)
        else:
            self.open_video(str(p))

    def open_video(self, path: str):
        # holiday.mp4 -> holiday.bbg; photos keep their extension (holiday.jpg.bbg), so a
        # photo and a video with the same name don't share one.
        root = Path(path).with_name(Path(path).name + ".bbg") if is_photo(path) else Path(path).with_suffix(".bbg")
        if (root / "project.json").exists():
            ans = QMessageBox.question(self, "Open video",
                                       f"You've worked on {Path(path).name} before. Carry on where you left off?\n"
                                       "(No starts again and discards that work.)",
                                       QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if ans == QMessageBox.Cancel:
                return
            if ans == QMessageBox.Yes:
                self.load_project(Project.open(root))
                return
        try:
            p = Project.create(root, path, overwrite=True)
        except Exception as e:
            QMessageBox.warning(self, "Open video", f"BBG can't open {Path(path).name}:\n{e}")
            return
        self.load_project(p)

    def load_project(self, p: Project):
        if self.reader is not None:
            self.reader.close()
        if self.backend_override:
            p.backend = self.backend_override
        self.project = p
        self.reader = open_media(p.video_path)
        self.transport_bar.setVisible(not p.is_photo)
        self.timeline.setVisible(not p.is_photo)
        self._bg_source = None
        self._rgb = None
        self._checker = checkerboard(*p.work_size)
        self.selected = None
        self.model_ready = False
        print(f"Opened {p.video_path} (project {p.root})", flush=True)
        settings().setValue("recent_project", str(p.root))
        remember_folder(p.video_path)
        self.pages.setCurrentIndex(1)
        self._select_view("overlay")
        self._sync_settings_widgets()
        self.mode_remove.blockSignals(True)
        (self.mode_remove if p.mode == "remove" else self.mode_keep).setChecked(True)
        self.mode_remove.blockSignals(False)
        self._mode_words()
        self.request.emit("open", (p,))
        self._ensure_model()
        self._refresh_objects()
        self._refresh_timeline()
        self._show_trim()
        self._clear_history()
        self.show_frame(0)
        self.find_edit.setFocus()
        if p.is_photo:
            self.statusBar().showMessage(f"{Path(p.video_path).name}: {p.info.width}×{p.info.height} photo", 8000)
        else:
            self.statusBar().showMessage(
                f"{Path(p.video_path).name}: {p.info.width}×{p.info.height}, {p.info.n_frames} frames, "
                f"{p.info.fps:.2f} fps" + (" (HDR)" if p.info.is_hdr else ""), 8000)

    # -- drag and drop ------------------------------------------------------------

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and first_openable(e.mimeData().urls()):
            e.acceptProposedAction()
            self.welcome.set_drag_highlight(True)
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if e.mimeData().hasUrls() and first_openable(e.mimeData().urls()):
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.welcome.set_drag_highlight(False)

    def dropEvent(self, e):
        self.welcome.set_drag_highlight(False)
        path = first_openable(e.mimeData().urls()) if e.mimeData().hasUrls() else None
        if path:
            e.acceptProposedAction()
            self.activateWindow()
            # After the drop finishes: a dialog inside a drop handler can hang the drag.
            QTimer.singleShot(0, lambda: self.open_path(path))

    def _accept_model_licence(self, m) -> bool:
        """Before the model's first download: Meta's terms, accepted or not."""
        box = QMessageBox(self)
        box.setWindowTitle(f"Download {m.MODEL_NAME}")
        box.setTextFormat(Qt.RichText)
        box.setText(
            f"BBG uses Meta's <b>{m.MODEL_NAME}</b> model ({m.MODEL_SIZE}), downloaded once.<br><br>"
            f"Its weights are under the <a href='{m.SAM_LICENSE_URL}'>SAM License</a>, not BBG's "
            "Apache-2.0 licence. It allows use and redistribution, but forbids military, "
            "warfare and other trade-controlled uses, and Meta may change its terms.<br><br>"
            "Accept the SAM License and download?")
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        return box.exec() == QMessageBox.Yes

    def _ensure_model(self):
        name = self.project.backend
        if name.startswith("sam3"):
            from ..backends import sam3_module

            m = sam3_module(name)
            if not m.model_cached(m.MODEL_ID):
                if not self._accept_model_licence(m):
                    self.statusBar().showMessage("No model: selection and tracking are unavailable")
                    self._update_guide()
                    return
                self._start_busy("download", f"Downloading {m.MODEL_NAME} ({m.MODEL_SIZE})…", progress=True)
                self.request.emit("download", (name,))
                return
        self._start_busy("load", "Loading the model…")
        self.request.emit("load", (name,))

    def _on_needs_login(self, model_name: str):
        """Meta's gated weights: walk the user through a Hugging Face sign-in."""
        from PySide6.QtWidgets import QInputDialog

        from ..backends import HF_TOKENS_URL, sam3_module

        self._end_busy()
        m = sam3_module(self.project.backend)
        first = ("BBG couldn't download it from ModelScope (see the log), so it's trying Hugging Face.\n"
                 if hasattr(m, "MODELSCOPE_PAGE") else "")
        token, ok = QInputDialog.getText(
            self, "Sign in to download the model",
            first + f"Meta only lets signed-in Hugging Face users who accepted its terms download {model_name}.\n\n"
            "1. Make a free account at huggingface.co (or sign in).\n"
            f"2. Open {m.MODEL_PAGE} and accept the terms. Approval can take a while.\n"
            f"3. Make an access token (type: Read) at {HF_TOKENS_URL}\n\n"
            "Paste the token here:", QLineEdit.Password)
        if not ok or not token.strip():
            self.statusBar().showMessage("No model: selection and tracking are unavailable")
            return
        self._start_busy("login", "Signing in…")
        self.request.emit("login", (token.strip(),))

    def _sync_settings_widgets(self):
        p = self.project
        for w in (self.quality, self.bg_mode, self.grow, self.feather, self.smooth, self.hair):
            w.blockSignals(True)
        self.hair.setChecked(p.edges.hair and self.hair.isEnabled())
        self.quality.setCurrentIndex(0 if p.track.quality == "balanced" else 1)
        self.bg_mode.setCurrentIndex(MODES.index(p.background.mode))
        self.grow.setValue(int(round(p.edges.grow)))
        self.feather.setValue(int(round(p.edges.feather * 2)))
        self.smooth.setValue(int(round(p.edges.temporal * 100)))
        for w in (self.quality, self.bg_mode, self.grow, self.feather, self.smooth, self.hair):
            w.blockSignals(False)

    # -- frames and preview -------------------------------------------------------

    def show_frame(self, i: int):
        if self.project is None:
            return
        i = max(0, min(self.project.info.n_frames - 1, int(i)))
        self.frame = i
        self._rgb = self.reader.frame(i, size=self.project.work_size)
        self.render()

    def step(self, d: int):
        self.show_frame(self.frame + d)

    def _jump_flag(self, d: int):
        f = self.timeline.next_flag(self.frame, d)
        if f is not None:
            self.show_frame(f)

    def preview(self) -> np.ndarray:
        p, rgb, f = self.project, self._rgb, self.frame
        objs = list(p.objects.values())
        if self.view_mode == "overlay":
            items = []
            for o in objs:
                m = p.cache.get(o.id, f)
                colour = o.colour if o.id != self.selected else (255, 255, 255)
                items.append((m, colour, o.keep))
            return overlay(rgb, items)
        alpha = union([p.cache.get(o.id, f) for o in objs if o.keep], p.work_size)
        scale = p.work_size[0] / p.info.width
        alpha = feather(grow_shrink(alpha, p.edges.grow * scale), p.edges.feather * scale)
        if p.edges.hair and self.hair.isEnabled():
            hit = self._matte_cache.get((f, self._mask_version))
            if hit is not None:
                alpha, rgb = hit
            else:
                self._request_matte(f, rgb, alpha)
        remove = p.mode == "remove"
        original = self._rgb
        if remove:
            alpha = 1.0 - alpha
        if self.view_mode == "matte":
            return (alpha * 255).astype(np.uint8)
        if remove and p.background.mode == "erase":
            hit = self._erase_cache.get((f, self._mask_version))
            if hit is None:
                self._request_erase(f, original)
            else:
                return compose(rgb, alpha, hit)
        if self._bg_source is None:
            try:
                self._bg_source = BackgroundSource(p.background, p.work_size)
            except ValueError as e:
                self.statusBar().showMessage(str(e), 5000)
                self._bg_source = BackgroundSource(BackgroundSettings("transparent"), p.work_size)
        bg = self._bg_source.frame(f, rgb)
        return compose(rgb, alpha, self._checker if bg is None else bg)

    def render(self):
        if self.project is None or self._rgb is None:
            return
        self.viewer.set_image(to_qimage(self.preview()))
        self.timeline.set_frame(self.frame)
        n = self.project.info.n_frames
        t = self.reader.time(self.frame)
        keyed = [o.label for o in self.project.objects.values() if self.frame in self.project.anchor_frames(o.id)]
        self.frame_label.setText(f"frame {self.frame + 1}/{n} · {t:.2f}s" +
                                 (f" · keyframe: {', '.join(keyed)}" if keyed else ""))

    def _set_view(self, mode: str):
        self.view_mode = mode
        self.render()

    def _select_view(self, mode: str):
        """Switch the view and its radio button together."""
        self.view_buttons[mode].setChecked(True)
        self.view_mode = mode

    def toggle_play(self):
        if self._play_timer.isActive():
            self._play_timer.stop()
            self._play_iter = None
            self.play_button.setText("▶︎ Play")
            return
        if self.project is None:
            return
        self._play_iter = self.reader.iter_frames(self.frame, self.project.info.n_frames - 1,
                                                  size=self.project.work_size)
        self._play_timer.start(int(1000 / max(1.0, self.project.info.fps)))
        self.play_button.setText("❚❚ Pause")

    def _play_tick(self):
        try:
            idx, rgb = next(self._play_iter)
        except (StopIteration, TypeError):
            self.toggle_play()
            return
        self.frame, self._rgb = idx, rgb
        self.render()

    # -- lists ------------------------------------------------------------------

    def _refresh_objects(self):
        self.objects.blockSignals(True)
        self.objects.clear()
        current = None
        for o in list(self.project.objects.values()):
            it = QListWidgetItem(swatch(o.colour), o.label)
            it.setData(Qt.UserRole, o.id)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            it.setCheckState(Qt.Checked if o.keep else Qt.Unchecked)
            tip = f"{o.source}" + (f" '{o.phrase}'" if o.phrase else "")
            it.setToolTip(f"{tip}; keyframes on frames {[f + 1 for f in self.project.anchor_frames(o.id)]}")
            self.objects.addItem(it)
            if o.id == self.selected:
                current = it
        if current is not None:
            self.objects.setCurrentItem(current)
        self.objects.blockSignals(False)
        self._update_guide()

    def _refresh_timeline(self):
        p = self.project
        if p is None:
            return
        rows = []
        for o in list(p.objects.values()):
            s = p.cache.scores(o.id)
            rows.append({"label": o.label, "colour": o.colour, "keep": o.keep,
                         "present": np.nan_to_num(s, nan=0.0) >= 0.5,
                         "keyframes": p.anchor_frames(o.id)})
        flags = find_flags(p)
        self.timeline.set_data(p.info.n_frames, rows, flags)
        self.flag_label.setText(f"{len(flags)} flag(s) to review" if flags else "")
        self._last_timeline = time.monotonic()

    def _on_item_changed(self, it: QListWidgetItem):
        o = self.project.objects.get(it.data(Qt.UserRole))
        if o is None:
            return
        keep, label = it.checkState() == Qt.Checked, it.text().strip() or o.label
        if (keep, label) == (o.keep, o.label):
            return
        self._checkpoint(("Tick" if keep else "Untick") if label == o.label else "Rename")
        o.keep, o.label = keep, label
        self._masks_changed()
        self._update_guide()
        self._refresh_timeline()
        self.render()

    def _on_current_changed(self, cur, _prev):
        self.selected = cur.data(Qt.UserRole) if cur is not None else None
        self.render()

    # -- prompts ------------------------------------------------------------------

    def _req(self, op, *args):
        if self.project is None:
            return
        self.request.emit(op, args)

    def _can_prompt(self) -> bool:
        if self.project is None:
            return False
        if self.busy is not None:
            self.statusBar().showMessage(f"Busy ({self.busy}): wait or cancel", 3000)
            return False
        return True

    def _on_find(self):
        text = self.find_edit.text().strip()
        if text and self._can_prompt():
            self._start_busy("find", f"Finding '{text}'…")
            self._checkpoint(f"Find '{text}'")
            self._req("find", self.frame, text)

    def _on_click(self, x, y, positive):
        if not self._can_prompt():
            return
        obj = None if (self.new_button.isChecked() or self.selected is None) else self.selected
        if obj is None and not positive:
            self.statusBar().showMessage(f"{ALT}-click subtracts from the selected object: select one first", 4000)
            return
        self._start_busy("click", "Segmenting…")
        self._checkpoint("Click")
        self._req("click", self.frame, x, y, positive, obj)

    def _on_box(self, x1, y1, x2, y2):
        if not self._can_prompt():
            return
        if self.similar_action.isChecked():
            self._start_busy("similar", "Finding look-alikes…")
            self._checkpoint("Find look-alikes")
            self._req("similar", self.frame, (x1, y1, x2, y2))
        else:
            self._start_busy("box", "Segmenting…")
            self._checkpoint("Box")
            self._req("box", self.frame, (x1, y1, x2, y2), None)

    def _delete_selected(self):
        if self.selected is not None and self._can_prompt():
            self._start_busy("delete", "Deleting…")
            self._checkpoint("Delete")
            self._req("delete", self.selected)

    def _merge_selected(self):
        if self.selected is None or not self._can_prompt():
            return
        others = [o for o in self.project.objects.values() if o.id != self.selected]
        if not others:
            return
        from PySide6.QtWidgets import QInputDialog

        src = self.project.objects[self.selected]
        label, ok = QInputDialog.getItem(self, "Merge", f"Merge '{src.label}' into:",
                                         [o.label for o in others], 0, False)
        if not ok:
            return
        dst = next(o for o in others if o.label == label)
        self._start_busy("merge", "Merging…")
        self._checkpoint("Merge")
        self._req("merge", src.id, dst.id)

    def _clear_keyframe(self):
        if self.selected is None or not self._can_prompt():
            return
        if self.frame not in self.project.anchor_frames(self.selected):
            self.statusBar().showMessage("The selected object has no keyframe on this frame", 4000)
            return
        self._start_busy("clear_keyframe", "Removing keyframe…")
        self._checkpoint("Undo the fix")
        self._req("clear_keyframe", self.frame, self.selected)

    # -- settings ------------------------------------------------------------------

    def _quality_changed(self):
        if self.project:
            self.project.track.quality = self.quality.currentData()

    def _edges_changed(self):
        if self.project is None:
            return
        e = self.project.edges
        e.grow = float(self.grow.value())
        e.feather = self.feather.value() / 2.0
        e.temporal = self.smooth.value() / 100.0
        self._masks_changed()
        self.render()

    # -- keep or remove -----------------------------------------------------------------

    def _mode_changed(self, remove: bool) -> None:
        if self.project is None:
            return
        if self.busy is not None:  # not while a job runs: put the switch back
            self.mode_remove.blockSignals(True)
            (self.mode_remove if self.project.mode == "remove" else self.mode_keep).setChecked(True)
            self.mode_remove.blockSignals(False)
            self.statusBar().showMessage(f"Busy ({self.busy}): wait or cancel", 3000)
            return
        self.project.mode = "remove" if remove else "keep"
        if not remove and self.project.background.mode == "erase":
            self.project.background.mode = "blur"
        self._bg_source = None
        self._mode_words()
        self._masks_changed()
        self._sync_settings_widgets()
        self.render()
        self._req("save")

    def _mode_words(self) -> None:
        remove = self.project is not None and self.project.mode == "remove"
        self.find_box.setTitle("What do you want to remove?" if remove else "What do you want to keep?")
        self.obj_box.setTitle("Objects to remove (untick to leave one in)" if remove
                              else "Kept objects (untick to drop one)")
        label = "Remove objects…" if remove else "Remove background…"
        self.remove_button.setText(label)
        self.a_remove.setText(label)
        self._update_guide()

    def _request_erase(self, frame: int, rgb) -> None:
        job = (frame, self._mask_version, rgb.copy())
        if self._erase_pending:
            self._erase_next = job
            return
        self._erase_pending = True
        self.request.emit("erase_preview", job)

    def _on_erase_preview(self, result) -> None:
        frame, version, bg = result
        self._erase_pending = False
        if bg is not None and version == self._mask_version:
            self._erase_cache[(frame, version)] = bg
            while len(self._erase_cache) > 24:
                self._erase_cache.pop(next(iter(self._erase_cache)))
        nxt, self._erase_next = self._erase_next, None
        if nxt is not None and nxt[1] == self._mask_version and (nxt[0], nxt[1]) not in self._erase_cache:
            self._erase_pending = True
            self.request.emit("erase_preview", nxt)
        if frame == self.frame:
            self.render()

    # -- soft edges ------------------------------------------------------------------

    def _masks_changed(self) -> None:
        """What's kept, or how its edges look, changed: earlier soft-edge previews are stale."""
        self._mask_version += 1
        self._matte_cache.clear()
        self._erase_cache.clear()

    def _hair_toggled(self, on: bool) -> None:
        from .. import matting

        if self.project is None:
            return
        if on and not matting.model_cached():
            ans = QMessageBox.question(
                self, "Soft edges",
                f"Soft edges use the ViTMatte model ({matting.MODEL_SIZE}, {matting.LICENSE} licence), "
                "downloaded once from Hugging Face. Download it now?")
            if ans != QMessageBox.Yes or not self._can_prompt():
                self.hair.blockSignals(True)
                self.hair.setChecked(False)
                self.hair.blockSignals(False)
                return
            self._start_busy("matting_download", "Downloading the soft-edge model…")
            self._req("matting_download")
            return
        self.project.edges.hair = on
        self._masks_changed()
        self.render()

    def _request_matte(self, frame: int, rgb, alpha) -> None:
        job = (frame, self._mask_version, rgb.copy(), alpha.astype(np.float32))
        if self._matte_pending:
            self._matte_next = job  # only the latest frame is worth doing next
            return
        self._matte_pending = True
        self.request.emit("matte_preview", job)

    def _on_matte_preview(self, result) -> None:
        frame, version, alpha, rgb = result
        self._matte_pending = False
        if alpha is not None and version == self._mask_version:
            self._matte_cache[(frame, version)] = (alpha, rgb)
            while len(self._matte_cache) > 24:
                self._matte_cache.pop(next(iter(self._matte_cache)))
        nxt, self._matte_next = self._matte_next, None
        if nxt is not None and nxt[1] == self._mask_version and (nxt[0], nxt[1]) not in self._matte_cache:
            self._matte_pending = True
            self.request.emit("matte_preview", nxt)
        if frame == self.frame:
            self.render()

    def _bg_changed(self):
        if self.project is None:
            return
        self.project.background.mode = self.bg_mode.currentData()
        self._bg_source = None
        if self.project.background.mode in ("image", "video", "colour") and not self._bg_ready():
            self._bg_pick()
        if self.view_mode != "result":
            self._select_view("result")
        self.render()

    def _bg_ready(self) -> bool:
        b = self.project.background
        return (b.mode == "image" and b.image_path) or (b.mode == "video" and b.video_path) or b.mode == "colour"

    def _bg_pick(self):
        if self.project is None:
            return
        b = self.project.background
        if b.mode == "colour":
            c = QColorDialog.getColor(QColor(*b.colour), self, "Background colour")
            if c.isValid():
                b.colour = (c.red(), c.green(), c.blue())
        elif b.mode == "image":
            p, _ = QFileDialog.getOpenFileName(self, "Background image", last_folder(), IMAGE_FILTER)
            if p:
                b.image_path = p
        elif b.mode == "video":
            p, _ = QFileDialog.getOpenFileName(self, "Background video", last_folder(), VIDEO_FILTER)
            if p:
                b.video_path = p
        self._bg_source = None
        self.render()

    # -- updates ------------------------------------------------------------------------

    def check_updates(self, manual: bool = False) -> None:
        """Ask GitHub, off the UI thread; the answer arrives on update_checked."""
        import threading

        from .. import update

        if not manual:
            last = float(settings().value("update/last_check", 0) or 0)
            if time.time() - last < 24 * 3600:
                return
        settings().setValue("update/last_check", time.time())
        if manual:
            self.statusBar().showMessage("Checking for updates…")
        threading.Thread(target=lambda: self.update_checked.emit(update.latest(), manual), daemon=True).start()

    def _on_update_checked(self, latest, manual: bool) -> None:
        from .. import update

        info = update.build_info()
        is_newer = update.newer(info, latest)
        if is_newer and not manual:  # a quiet note, no dialog
            self.a_update.setText("Update BBG (a new version is out)…")
            self.statusBar().showMessage("A newer BBG is available: Help → Update BBG.", 15000)
            return
        if not manual:
            return
        self.statusBar().clearMessage()
        box = QMessageBox(self)
        box.setWindowTitle("Updates")
        if is_newer:
            box.setText(f"A newer BBG is available (from {latest.date:%d %b %Y}: {latest.message}).\n\n"
                        f"This copy: {update.describe_copy(info)}.")
            go = box.addButton("Update now" if update.can_self_update() else "Show how to update",
                               QMessageBox.AcceptRole)
            box.addButton("Later", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is go:
                self._update_now()
        elif is_newer is False:
            box.setText(f"You have the latest BBG ({update.describe_copy(info)}).")
            box.exec()
        else:
            box.setText("BBG couldn't check for updates. This computer may be offline, or BBG's page on "
                        "GitHub may be private (then only your browser, signed in, can see it).")
            go = box.addButton("Open the download page", QMessageBox.AcceptRole)
            box.addButton("Close", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is go:
                self._open_url(update.SETUP_URL if update.can_self_update() else update.UPDATE_HELP)

    def _open_url(self, url: str) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl(url))

    def _update_now(self) -> None:
        import tempfile
        import threading

        from .. import update

        if not update.can_self_update():
            self._open_url(update.UPDATE_HELP)
            return
        if self.busy is not None:
            QMessageBox.information(self, "Updates", "Wait for BBG to finish, then update.")
            return
        dest = Path(tempfile.gettempdir()) / "BBG-Setup.exe"
        self.statusBar().showMessage("Downloading the new BBG…")

        def work():
            try:
                self.setup_downloaded.emit(update.download_setup(dest), "")
            except Exception as e:
                self.setup_downloaded.emit(None, str(e))

        threading.Thread(target=work, daemon=True).start()

    def _on_setup_downloaded(self, path, error: str) -> None:
        import subprocess

        from .. import update

        if path is None:  # e.g. a private page: the browser, signed in, can fetch it
            QMessageBox.information(
                self, "Updates", "BBG couldn't download the update itself, so your browser will. When it "
                "has downloaded, close BBG and double-click BBG-Setup.exe.\n\n" f"({error})")
            self._open_url(update.SETUP_URL)
            return
        if self.project is not None:
            self.request.emit("save", ())
        subprocess.Popen([str(path)], close_fds=True)
        self.statusBar().showMessage("The BBG installer is starting; BBG closes now.")
        QTimer.singleShot(1500, self.close)

    # -- undo and redo ------------------------------------------------------------------

    def _checkpoint(self, label: str) -> None:
        """Before an edit: remember how things were, for Undo."""
        from ..undo import snapshot

        self._undo.append(snapshot(self.project, label))
        del self._undo[:-UNDO_STEPS]
        self._redo.clear()
        self._show_undo()

    def _clear_history(self) -> None:
        self._undo.clear()
        self._redo.clear()
        self._show_undo()

    def _show_undo(self) -> None:
        idle = self.busy is None and self.project is not None
        self.a_undo.setEnabled(idle and bool(self._undo))
        self.a_redo.setEnabled(idle and bool(self._redo))
        self.a_undo.setText(f"Undo {self._undo[-1].label}" if self._undo else "Undo")
        self.a_redo.setText(f"Redo {self._redo[-1].label}" if self._redo else "Redo")

    def undo(self):
        self._step_history(self._undo, self._redo, "Undid")

    def redo(self):
        self._step_history(self._redo, self._undo, "Redid")

    def _step_history(self, take: list, keep: list, verb: str) -> None:
        from ..undo import snapshot

        if not take or not self._can_prompt():
            return
        snap = take.pop()
        keep.append(snapshot(self.project, snap.label))
        self._history_message = f"{verb} {snap.label}"
        self._start_busy("restore", f"{verb[:-1]}ing {snap.label}…")
        self._req("restore", snap)

    # -- the part of the video used ----------------------------------------------------

    def mark_start(self):
        if self.project is not None:
            self._set_trim(self.frame, self.project.frame_range()[1])

    def mark_end(self):
        if self.project is not None:
            self._set_trim(self.project.frame_range()[0], self.frame)

    def clear_trim(self):
        if self.project is not None:
            self._set_trim(None, None)

    def _set_trim(self, first, last):
        if not self._can_prompt():
            return
        self._checkpoint("Marks")
        self.project.set_trim(first, last)
        self._show_trim()
        self._req("save")

    def _show_trim(self):
        p = self.project
        self.timeline.set_trim(p.trim if p else None)
        self.use_all_button.setVisible(bool(p and p.trim))
        if p and p.trim:
            a, b = p.trim
            self.trim_label.setText(f"Using {self.reader.time(a):.1f}–{self.reader.time(b):.1f} s "
                                    f"({b - a + 1} frames)")
        else:
            self.trim_label.setText("")

    # -- how long, and telling the user when it's done --------------------------------------

    def _device(self) -> str:
        be = self.engine.backend
        return str(getattr(be, "device", None) or ("mlx" if self.project.backend.endswith("mlx") else "cpu"))

    def _estimate_text(self) -> str:
        from .speed import describe, estimate

        seconds, to_track = estimate(self.project, self.project.backend, self._device())
        if seconds is None:
            return (f"BBG will follow what you chose through {to_track} frames, then save. The first "
                    "time, it measures how fast this computer is: the time left shows once it has started.")
        return f"This will take {describe(seconds)}."

    def _remember_speeds(self, track=None, saved=None):
        from .speed import remember_saving, remember_tracking

        p = self.project
        if track is not None and not track.cancelled:
            remember_tracking(p.backend, self._device(), track.frames, track.seconds, max(1, len(p.objects)))
        if saved is not None and not saved.cancelled:
            remember_saving(saved.frames, saved.seconds, p.info.width, p.info.height)

    def notify_done(self, title: str, text: str) -> None:
        """After a long job: flash the taskbar button (bounce the Dock icon), and
        if BBG isn't the window in front, show a notification."""
        from PySide6.QtWidgets import QApplication, QSystemTrayIcon

        QApplication.alert(self)
        if self.isActiveWindow() or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if self._tray is None:
            self._tray = QSystemTrayIcon(QApplication.windowIcon(), self)
            self._tray.setToolTip("BBG")
            self._tray.messageClicked.connect(self._bring_to_front)
        self._tray.show()
        self._tray.showMessage(title, text, QSystemTrayIcon.Information, 10000)
        QTimer.singleShot(20000, self._tray.hide)

    def _bring_to_front(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _maybe_notify(self, title: str, text: str) -> None:
        if time.monotonic() - self._busy_t0 >= LONG_JOB:
            self.notify_done(title, text)

    # -- long jobs ------------------------------------------------------------------

    def track(self):
        if not self._can_prompt():
            return
        if not self.project.objects:
            QMessageBox.information(self, "Track", "First say what to keep: type it in the box on "
                                    "the right and press Find, or click on it in the picture.")
            return
        from .speed import describe, estimate

        seconds, _ = estimate(self.project, self.project.backend, self._device())
        when = f" ({describe(seconds)})" if seconds is not None else ""
        self._start_busy("track", f"Following what you chose through the video{when}…", progress=True)
        self._req("track")

    def remove_background(self):
        """The one button: ask what the video is for, then track and save in one go."""
        if not self._ready_to_save():
            return
        if self.project.is_photo:
            d = PhotoSaveDialog(self, self.project)
        else:
            d = SaveDialog(self, self.project, note=self._estimate_text())
        accepted = d.exec() == QDialog.Accepted
        if d.more:
            self.export()
            return
        if not accepted:
            return
        self._bg_source = None
        self._sync_settings_widgets()
        self._finish(*d.result_args(), **(d.options() if hasattr(d, "options") else {}))

    def export(self):
        """Every format (File → Save in another format…)."""
        if not self._ready_to_save():
            return
        d = ExportDialog(self, self.project)
        if d.exec() != QDialog.Accepted:
            return
        self._finish(*d.result_args())

    def _ready_to_save(self) -> bool:
        if not self._can_prompt():
            return False
        if not any(o.keep for o in self.project.objects.values()):
            QMessageBox.information(
                self, "Remove background",
                "First say what to keep: type it in the box on the right and press Find, or click "
                "on it in the picture." if not self.project.objects else
                "Nothing is ticked, so nothing would be kept. Tick what you want to keep.")
            return False
        return True

    def _finish(self, path: str, fmt: str, shape: str | None = None, max_mb: float | None = None):
        from ..tracking import plan

        self._finish_name = Path(path).name
        self._finish_tracks = bool(plan(self.project))
        self._start_busy("finish", "Removing the background…", progress=True)
        d = QProgressDialog("Getting started…", "Cancel", 0, 0, self)
        d.setWindowTitle("Removing the background")
        d.setWindowModality(Qt.WindowModal)
        d.setMinimumDuration(0)
        d.setAutoClose(False)
        d.setAutoReset(False)
        d.setMinimumWidth(420)
        d.canceled.connect(self.cancel_job)
        d.show()
        self._progress_dialog = d
        self._req("finish", path, fmt, shape, max_mb)

    def _close_progress(self):
        if self._progress_dialog is not None:
            self._progress_dialog.canceled.disconnect(self.cancel_job)
            self._progress_dialog.close()
            self._progress_dialog.deleteLater()
            self._progress_dialog = None

    def _show_done(self, report):
        """The saved video: say where it is, and offer to show or play it."""
        photo = self.project is not None and self.project.is_photo
        text = f"Your {'photo' if photo else 'video'} is saved as\n{report.path}"
        for w in report.warnings:
            text += f"\n\n⚠ {w}"
        if report.audio_error:
            text += f"\n\n⚠ The sound couldn't be carried over: {report.audio_error}"
        box = QMessageBox(self)
        box.setWindowTitle("Done")
        box.setIcon(QMessageBox.Information)
        box.setText(text)
        show = box.addButton(REVEAL, QMessageBox.ActionRole)
        play = (box.addButton("Open it" if photo else "Play it", QMessageBox.ActionRole)
                if Path(report.path).is_file() else None)
        box.addButton("Close", QMessageBox.AcceptRole)
        box.exec()
        if box.clickedButton() is show:
            reveal(report.path)
        elif play is not None and box.clickedButton() is play:
            open_file(report.path)

    # -- a folder of videos ------------------------------------------------------------

    def _backend_name(self) -> str:
        return self.backend_override or (self.project.backend if self.project else "sam3")

    def _batch_estimate(self, videos, phrases) -> str:
        from .simple import quick_frames
        from .speed import SAVE_DEFAULT, _get, describe, track_key

        frames = sum(quick_frames(v) for v in videos)
        per = _get(track_key(self._backend_name(), self._device() if self.project else "cpu"))
        if self.engine.backend is not None:
            per = _get(track_key(self._backend_name(), str(getattr(self.engine.backend, "device", "cpu")))) or per
        head = f"{len(videos)} videos, {frames:,} frames in all."
        if per is None:
            return head + " The time left shows once BBG has measured this computer's speed."
        seconds = frames * (len(phrases) * per + 2 * (_get("speed/save") or SAVE_DEFAULT))
        return head + f" This will take {describe(seconds)}."

    def batch_folder(self):
        if self.busy is not None:
            QMessageBox.information(self, "BBG", "BBG is busy. Wait for it to finish, or press Cancel.")
            return
        from .simple import BatchDialog

        d = BatchDialog(self, last_folder(), estimator=self._batch_estimate)
        if d.exec() != QDialog.Accepted:
            return
        videos, phrases, fmt, background, out_dir = d.result_args()
        mode = d.mode()
        name = self._backend_name()
        download = False
        if name.startswith("sam3"):
            from ..backends import sam3_module

            m = sam3_module(name)
            if not m.model_cached(m.MODEL_ID):
                if not self._accept_model_licence(m):
                    return
                download = True
        self._batch_out = out_dir or str(Path(videos[0]).parent)
        self._start_busy("batch", f"Removing the background from {len(videos)} videos…", progress=True)
        pd = QProgressDialog("Getting started…", "Cancel", 0, 0, self)
        pd.setWindowTitle("Removing the background")
        pd.setWindowModality(Qt.WindowModal)
        pd.setMinimumDuration(0)
        pd.setAutoClose(False)
        pd.setAutoReset(False)
        pd.setMinimumWidth(460)
        pd.canceled.connect(self.cancel_job)
        pd.show()
        self._progress_dialog = pd
        self.request.emit("batch", (name, [str(v) for v in videos], phrases, fmt, background, out_dir, download,
                                    mode))

    def _on_batch_progress(self, i: int, n: int, name: str, stage: str, done: int, total: int):
        d = self._progress_dialog
        if d is None:
            return
        words = {"finding": "looking for what to keep", "tracking": "following it through the video",
                 "saving": "saving"}.get(stage, stage)
        head = f"Video {i + 1} of {n}: {name}" if name else "Getting ready"
        d.setLabelText(f"{head}\n{words}…" + (f" {done} of {total}" if total else ""))
        d.setRange(0, max(1, total))
        d.setValue(min(done, max(1, total)))

    def _show_batch_done(self, items):
        done = [it for it in items if it.status == "done"]
        other = [it for it in items if it.status != "done"]
        text = f"Done: {len(done)} of {len(items)} videos."
        if other:
            text += "\n\n" + "\n".join(f"{Path(it.video).name}: {it.status}"
                                        + (f" ({it.message})" if it.message else "") for it in other[:12])
        box = QMessageBox(self)
        box.setWindowTitle("Done")
        box.setIcon(QMessageBox.Information if done else QMessageBox.Warning)
        box.setText(text)
        show = box.addButton(REVEAL, QMessageBox.ActionRole) if done else None
        box.addButton("Close", QMessageBox.AcceptRole)
        box.exec()
        if show is not None and box.clickedButton() is show:
            reveal(done[0].output)

    def cancel_job(self):
        if self.busy in ("track", "export", "finish", "batch"):
            self.engine.cancel.set()
            self.statusBar().showMessage("Cancelling…")
        elif self.new_button.isChecked() or self.similar_action.isChecked():
            self.new_button.setChecked(False)
            self.similar_action.setChecked(False)

    def _start_busy(self, op: str, message: str, progress: bool = False):
        self.busy = op
        self._busy_t0 = time.monotonic()
        self.statusBar().showMessage(message)
        self.progress.setVisible(progress)
        self.progress.setRange(0, 0 if not progress else 1)
        self._set_enabled()
        self._update_guide()

    def _end_busy(self):
        self.busy = None
        self.progress.setVisible(False)
        self.eta.setText("")
        self._close_progress()
        self._set_enabled()
        self._update_guide()

    def _set_enabled(self):
        has = self.project is not None
        idle = self.busy is None
        for a in (self.a_track, self.a_export, self.a_save, self.a_remove):
            a.setEnabled(has and idle)
        photo = has and self.project.is_photo
        self.a_track.setEnabled(has and idle and not photo)
        self.a_export.setEnabled(has and idle and not photo)
        self.a_open.setEnabled(idle)
        self.a_open_project.setEnabled(idle)
        self.a_cancel.setEnabled(self.busy in ("track", "export", "finish", "batch"))
        self.a_batch.setEnabled(idle)
        self._show_undo()
        for w in (self.find_button, self.find_edit, self.delete_button, self.more_objects,
                  self.remove_button):
            w.setEnabled(has and idle)

    # -- engine replies ---------------------------------------------------------------

    def _on_finished(self, op: str, result):
        if op == "open":
            return
        if op == "matte_preview":  # not a job either
            self._on_matte_preview(result)
            return
        if op == "erase_preview":
            self._on_erase_preview(result)
            return
        if op == "matting_download":
            self._end_busy()
            self.project.edges.hair = True
            self._masks_changed()
            self.statusBar().showMessage("Soft edges are on. They're used when saving.", 6000)
            self.render()
            return
        if op == "save":  # not a job: its reply mustn't end one that started since
            if self.busy is None:
                self.statusBar().showMessage(f"Saved {result}", 3000)
            return
        if op == "download":
            if result is None:  # waiting for a sign-in (needs_login)
                return
            self._start_busy("load", "Loading the model…")
            self.request.emit("load", (self.project.backend,))
            return
        if op == "login":
            self._start_busy("download", "Downloading the model…", progress=True)
            self.request.emit("download", (self.project.backend,))
            return
        self._end_busy()
        if op in ("find", "click", "box", "similar", "delete", "merge", "clear_keyframe", "track",
                  "finish", "restore"):
            self._masks_changed()
        if op == "load":
            self.model_ready = True
            self._update_guide()
            self.statusBar().showMessage("Ready.", 4000)
            return
        if op in ("click", "box") and result is not None:
            self.selected = result
            self.new_button.setChecked(False)
        elif op in ("find", "similar"):
            n = len(result)
            if not n and self._undo:
                self._undo.pop()  # nothing changed: nothing to undo
                self._show_undo()
            if n:
                self.statusBar().showMessage(f"Found {n} new object(s)", 5000)
                self.selected = result[0]
            elif op == "find":
                self.statusBar().showMessage(
                    f"Couldn't find '{self.find_edit.text().strip()}' on this frame. Try another "
                    "word (person, dog, car…), go to a frame where it's easy to see, or click on it.", 12000)
            else:
                self.statusBar().showMessage("No look-alikes found", 5000)
            self.similar_action.setChecked(False)
        elif op == "delete":
            self.selected = None
        elif op == "merge":
            self.selected = result
            self.statusBar().showMessage("Merged. Track again to re-track around its keyframes.", 8000)
        elif op == "restore":
            if self.selected not in self.project.objects:
                self.selected = None
            self._show_trim()
            msg = self._history_message
            if plan_needed(self.project):
                msg += ". Track again (or Remove background) to fill in the frames it changed."
            self.statusBar().showMessage(msg, 8000)
        elif op == "track":
            r = result
            self._clear_history()  # tracking rewrote the masks: earlier states can't come back cheaply
            self._remember_speeds(track=r)
            if not r.cancelled:
                self._maybe_notify("BBG has finished tracking", "Press Play to check the result.")
            msg = f"Tracked {r.frames} frames at {r.fps:.1f} fps"
            if r.new_objects:
                msg += f"; {len(r.new_objects)} new object(s) found"
            if r.cancelled:
                msg = "Tracking cancelled; " + msg
            else:
                msg += ". Press Play to check it."
                self._select_view("result")
            self.statusBar().showMessage(msg, 10000)
        elif op == "export":
            r = result
            self._remember_speeds(saved=r)
            text = f"Wrote {r.frames} frames to\n{r.path}"
            for w in r.warnings:
                text += f"\n\n⚠ {w}"
            if r.audio_error:
                text += f"\n\n⚠ Audio not carried over: {r.audio_error}"
            if r.cancelled:
                text = "Export cancelled.\n\n" + text
            QMessageBox.information(self, "Export", text)
        elif op == "batch":
            self._maybe_notify("BBG has finished the folder",
                               f"{sum(it.status == 'done' for it in result)} of {len(result)} videos done")
            self._show_batch_done(result)
            if self.project is None:
                return
        elif op == "finish":
            self._clear_history()  # tracking rewrote the masks
            if result.export is None or result.export.cancelled:
                self.statusBar().showMessage(
                    "Cancelled." + (" The saved file is incomplete." if result.export else ""), 8000)
            else:
                self._remember_speeds(track=result.track, saved=result.export)
                self._select_view("result")
                self._refresh_objects()
                self._refresh_timeline()
                self.render()
                self._maybe_notify("BBG has finished", f"Saved {Path(result.export.path).name}")
                self._show_done(result.export)
                return
        self._refresh_objects()
        self._refresh_timeline()
        self.render()

    def _on_failed(self, op: str, message: str):
        if op == "erase_preview":
            self._erase_pending = False
            self.statusBar().showMessage(f"Erase preview failed: {message}", 8000)
            return
        if op == "matte_preview":  # the preview stays as it was; the log has the details
            self._matte_pending = False
            self.statusBar().showMessage(f"Soft-edge preview failed: {message}", 8000)
            return
        if op == "matting_download":
            self.hair.blockSignals(True)
            self.hair.setChecked(False)
            self.hair.blockSignals(False)
        self._end_busy()
        what = {"finish": "Removing the background", "export": "Saving", "track": "Tracking",
                "batch": "Removing the background from the folder",
                "download": "Downloading the model", "load": "Loading the model",
                "login": "Signing in"}.get(op, op.capitalize())
        QMessageBox.warning(self, "BBG", f"{what} didn't work:\n{message}")

    def _on_progress(self, op: str, done: int, total: int, fps: float):
        self.progress.setRange(0, max(1, total))
        self.progress.setValue(done)
        if op == "download":  # done and total in MB, fps in MB/s
            text = f"{done:,} of {total:,} MB"
            if fps > 0 and total > done:
                secs = (total - done) / fps
                text += f" · {fps:.0f} MB/s · about {secs / 60:.0f} min left" if secs >= 90 else \
                    f" · {fps:.0f} MB/s · about {secs:.0f} s left"
            self.eta.setText(text)
            return
        left = ""
        if fps > 0 and total > done:
            secs = (total - done) / fps
            left = f"about {secs / 60:.0f} min left" if secs >= 90 else f"about {secs:.0f} s left"
            self.eta.setText(f"{done}/{total} · {fps:.1f} fps · ~{(total - done) / fps:.0f}s left")
        else:
            self.eta.setText(f"{done}/{total}")
        d = self._progress_dialog
        if d is not None:
            if op == "track":
                label = "Step 1 of 2: following what you chose through the video"
            else:
                label = ("Step 2 of 2: s" if self._finish_tracks else "S") + f"aving {self._finish_name}"
            d.setLabelText(f"{label}…\n{done} of {total} frames" + (f" · {left}" if left else ""))
            d.setRange(0, max(1, total))
            d.setValue(min(done, max(1, total)))

    def _on_frame_written(self, idx: int):
        self._matte_cache.pop((idx, self._mask_version), None)
        if idx == self.frame:
            self.render()
        if not self._refresh_timer.isActive() and time.monotonic() - self._last_timeline > 0.5:
            self._refresh_timer.start(0)

    # -- keys and closing ---------------------------------------------------------------

    def keyPressEvent(self, e):
        k = e.key()
        big = 10 if e.modifiers() & Qt.ShiftModifier else 1
        if k == Qt.Key_Left:
            self.step(-big)
        elif k == Qt.Key_Right:
            self.step(big)
        elif k == Qt.Key_Space:
            self.toggle_play()
        elif k in (Qt.Key_Delete, Qt.Key_Backspace) and self.viewer.hasFocus():
            self._delete_selected()
        elif k == Qt.Key_I and not e.modifiers():
            self.mark_start()
        elif k == Qt.Key_O and not e.modifiers():
            self.mark_end()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.engine.cancel.set()
        self._close_progress()
        if self.project is not None:
            self.request.emit("save", ())
        self.thread.quit()
        self.thread.wait(5000)
        if self.reader is not None:
            self.reader.close()
        super().closeEvent(e)

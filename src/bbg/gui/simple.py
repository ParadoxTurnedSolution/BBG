"""The parts of the GUI that keep BBG simple: the welcome screen, the
"Remove background" save dialog, and showing the result afterwards."""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QLayout, QLineEdit, QMessageBox, QPushButton, QRadioButton, QVBoxLayout, QWidget,
)

from ..project import Project
from ..video.writer import FORMATS, available_formats

VIDEO_EXTS = (".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm")
VIDEO_FILTER = "Video (*.mov *.mp4 *.m4v *.mkv *.avi *.webm);;All files (*)"
IMAGE_FILTER = "Images (*.png *.jpg *.jpeg *.tif *.tiff *.heic)"

if sys.platform == "darwin":
    REVEAL = "Show in Finder"
elif sys.platform == "win32":
    REVEAL = "Show in File Explorer"
else:
    REVEAL = "Show in folder"

PRIMARY_STYLE = ("QPushButton { background: #2f6fde; color: white; font-weight: bold; "
                 "border-radius: 6px; padding: 8px 18px; }"
                 "QPushButton:hover { background: #2a63c7; }"
                 "QPushButton:disabled { background: #9db5df; }")


def settings() -> QSettings:
    """BBG's remembered choices (BBG_SETTINGS: an .ini file instead, for tests)."""
    if os.environ.get("BBG_SETTINGS"):
        return QSettings(os.environ["BBG_SETTINGS"], QSettings.IniFormat)
    return QSettings("BBG", "BBG")


def last_folder() -> str:
    return str(settings().value("last_folder", "") or "")


def remember_folder(path: str | Path) -> None:
    p = Path(path)
    settings().setValue("last_folder", str(p if p.is_dir() else p.parent))


def openable(path: str | Path) -> bool:
    """A video file, or a BBG project folder."""
    p = Path(path)
    return (p / "project.json").is_file() or (p.is_file() and p.suffix.lower() in VIDEO_EXTS)


def first_openable(urls) -> str | None:
    """The first video or project among dropped URLs."""
    for u in urls:
        if u.isLocalFile() and openable(u.toLocalFile()):
            return u.toLocalFile()
    return None


def recent_project() -> str | None:
    p = settings().value("recent_project", "")
    return str(p) if p and (Path(str(p)) / "project.json").is_file() else None


def reveal(path: str | Path) -> None:
    """Show a file selected in Finder / File Explorer (or open its folder)."""
    p = Path(path)
    if sys.platform == "darwin":
        subprocess.Popen(["/usr/bin/open", "-R", str(p)])
    elif sys.platform == "win32":
        # explorer's exit code means nothing; /select needs the path joined on.
        subprocess.Popen(f'explorer /select,"{p}"')
    else:
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(p if p.is_dir() else p.parent)))


def open_file(path: str | Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def unique_path(path: Path) -> Path:
    """`path`, or `name 2.ext`, `name 3.ext`… if it is taken."""
    if not path.exists():
        return path
    n = 2
    while True:
        cand = path.with_name(f"{path.stem} {n}{path.suffix}")
        if not cand.exists():
            return cand
        n += 1


class WelcomePage(QWidget):
    """What BBG shows before a video is open: one obvious thing to do."""

    open_clicked = Signal()
    continue_clicked = Signal(str)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(2)
        title = QLabel("Remove the background from a video")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 26px; font-weight: bold")
        lay.addWidget(title)
        lay.addSpacing(18)

        self.drop = QFrame()
        self.drop.setObjectName("drop")
        self.drop.setStyleSheet("#drop { border: 3px dashed #9aa4b2; border-radius: 16px; }")
        self.drop.setMinimumSize(520, 240)
        dl = QVBoxLayout(self.drop)
        dl.addStretch(1)
        hint = QLabel("Drag a video here")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("font-size: 20px; color: #6b7480")
        dl.addWidget(hint)
        dl.addSpacing(8)
        orl = QLabel("or")
        orl.setAlignment(Qt.AlignCenter)
        orl.setStyleSheet("color: #6b7480")
        dl.addWidget(orl)
        dl.addSpacing(8)
        self.open_button = QPushButton("Choose a video…")
        self.open_button.setStyleSheet(PRIMARY_STYLE + "QPushButton { font-size: 17px; padding: 12px 28px; }")
        self.open_button.clicked.connect(self.open_clicked)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.open_button)
        row.addStretch(1)
        dl.addLayout(row)
        dl.addStretch(1)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.drop, 3)
        row.addStretch(1)
        lay.addLayout(row)

        lay.addSpacing(14)
        self.continue_button = QPushButton()
        self.continue_button.setFlat(True)
        self.continue_button.setStyleSheet("color: #2f6fde; font-size: 14px")
        self.continue_button.clicked.connect(
            lambda: self._recent and self.continue_clicked.emit(self._recent))
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.continue_button)
        row.addStretch(1)
        lay.addLayout(row)
        self._recent: str | None = None

        lay.addSpacing(18)
        steps = QLabel("<b>1.</b> Choose a video &nbsp;&nbsp; <b>2.</b> Say or click what to keep "
                       "&nbsp;&nbsp; <b>3.</b> Press <b>Remove background</b>")
        steps.setAlignment(Qt.AlignCenter)
        steps.setStyleSheet("color: #6b7480; font-size: 14px")
        lay.addWidget(steps)
        lay.addStretch(3)
        self.refresh()

    def refresh(self) -> None:
        self._recent = recent_project()
        if self._recent:
            try:
                name = Path(Project.open(self._recent).video_path).name
            except Exception:
                self._recent = None
        self.continue_button.setVisible(bool(self._recent))
        if self._recent:
            self.continue_button.setText(f"Or carry on with {name}")

    def set_drag_highlight(self, on: bool) -> None:
        colour = "#2f6fde" if on else "#9aa4b2"
        self.drop.setStyleSheet(f"#drop {{ border: 3px dashed {colour}; border-radius: 16px; }}")


# What people want the video for, and the format that gives it.
PURPOSES = [
    ("share", "To watch or share",
     "An MP4 that plays on any phone, computer or website. MP4 can't be see-through, "
     "so the background is replaced with:", ("h264", "hevc")),
    ("edit", "To edit in a video editor",
     "Keeps the background see-through, for Final Cut Pro, Premiere Pro, DaVinci Resolve "
     "and the like (ProRes 4444 .mov; the files are large).", ("prores4444",)),
    ("web", "For a web page",
     "A see-through WebM video, for web pages and browsers.", ("webm",)),
]
SHARE_BACKGROUNDS = [("blur", "The original background, blurred"),
                     ("colour", "A colour…"),
                     ("image", "A picture…"),
                     ("video", "Another video…")]


class SaveDialog(QDialog):
    """Remove background: what is it for, and where should it go."""

    def __init__(self, parent, project: Project, note: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Remove background")
        note_text = note
        self.project = project
        self.more = False  # "Other formats…" was chosen instead
        self.bg = replace(project.background)
        if self.bg.mode not in dict(SHARE_BACKGROUNDS):
            self.bg.mode = "blur"
        have = {f.key for f in available_formats()}
        self.purposes = []
        for key, title, text, fmts in PURPOSES:
            fmt = next((f for f in fmts if f in have), None)
            if fmt:
                self.purposes.append((key, title, text, fmt))

        lay = QVBoxLayout(self)
        lay.setSizeConstraint(QLayout.SetFixedSize)
        q = QLabel("What is the video for?")
        q.setStyleSheet("font-size: 15px; font-weight: bold")
        lay.addWidget(q)
        self.group = QButtonGroup(self)
        self.radios: dict[str, QRadioButton] = {}
        self.bg_combo = QComboBox()
        for k, t in SHARE_BACKGROUNDS:
            self.bg_combo.addItem(t, k)
        self.bg_combo.setCurrentIndex([k for k, _ in SHARE_BACKGROUNDS].index(self.bg.mode))
        self.bg_combo.activated.connect(self._bg_chosen)
        self.bg_label = QLabel()
        self.bg_label.setStyleSheet("color: #6b7480")
        remembered = settings().value("save_purpose", "share")
        for i, (key, title, text, _fmt) in enumerate(self.purposes):
            rb = QRadioButton(title)
            rb.setStyleSheet("font-weight: bold")
            self.group.addButton(rb, i)
            self.radios[key] = rb
            lay.addWidget(rb)
            note = QLabel(text)
            note.setWordWrap(True)
            # A fixed width, so the wrapped height is known and nothing is cut off.
            note.setFixedWidth(500)
            note.setStyleSheet("color: #6b7480; margin-left: 24px")
            lay.addWidget(note)
            if key == "share":
                row = QHBoxLayout()
                row.setContentsMargins(24, 0, 0, 0)
                row.addWidget(self.bg_combo, 1)
                row.addWidget(self.bg_label, 1)
                lay.addLayout(row)
            lay.addSpacing(6)
        key = remembered if remembered in self.radios else self.purposes[0][0]
        self.radios[key].setChecked(True)

        lay.addSpacing(6)
        row = QHBoxLayout()
        row.addWidget(QLabel("Save as"))
        self.path = QLineEdit()
        row.addWidget(self.path, 1)
        change = QPushButton("Change…")
        change.clicked.connect(self._browse)
        row.addWidget(change)
        lay.addLayout(row)

        if project.trim:
            a, b = project.trim
            note_text = (f"Only the part between the start and end marks is used (frames {a + 1}–{b + 1}). "
                         + note_text).strip()
        self.note = QLabel(note_text)
        self.note.setWordWrap(True)
        self.note.setFixedWidth(560)
        self.note.setStyleSheet("color: #6b7480")
        self.note.setVisible(bool(note_text))
        lay.addWidget(self.note)

        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Remove background", QDialogButtonBox.AcceptRole)
        self.ok.setStyleSheet(PRIMARY_STYLE.replace("padding: 8px 18px", "padding: 5px 16px"))
        self.ok.setDefault(True)
        buttons.addButton(QDialogButtonBox.Cancel)
        other = buttons.addButton("Other formats…", QDialogButtonBox.ResetRole)
        other.setToolTip("PNG frames, a matte, HEVC… with every option")
        other.clicked.connect(self._other)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

        stem = Path(project.video_path)
        self._base = stem.with_name(f"{stem.stem} (no background)")
        self.group.idToggled.connect(lambda _i, on: on and self._update())
        self._update()

    # -- state --------------------------------------------------------------

    def purpose(self) -> str:
        return self.purposes[max(0, self.group.checkedId())][0]

    def format(self) -> str:
        return self.purposes[max(0, self.group.checkedId())][3]

    def _update(self) -> None:
        ext = FORMATS[self.format()].ext
        cur = self.path.text().strip()
        if cur:
            p = Path(cur)
            self.path.setText(str(p.with_suffix(ext)))
        else:
            self.path.setText(str(unique_path(self._base.with_suffix(ext))))
        share = self.purpose() == "share"
        self.bg_combo.setEnabled(share)
        self.bg_label.setEnabled(share)
        self._describe_bg()

    def _describe_bg(self) -> None:
        b = self.bg
        text = ""
        if b.mode == "image" and b.image_path:
            text = Path(b.image_path).name
        elif b.mode == "video" and b.video_path:
            text = Path(b.video_path).name
        elif b.mode == "colour":
            text = "■ " + "#%02x%02x%02x" % tuple(b.colour)
        self.bg_label.setText(text)

    def _bg_chosen(self) -> None:
        self.bg.mode = self.bg_combo.currentData()
        self._pick_bg()
        self._describe_bg()

    def _pick_bg(self) -> bool:
        """Ask for the colour, picture or video a background needs. False if none."""
        b = self.bg
        if b.mode == "colour":
            c = QColorDialog.getColor(QColor(*b.colour), self, "Background colour")
            if c.isValid():
                b.colour = (c.red(), c.green(), c.blue())
            return True
        if b.mode == "image":
            p, _ = QFileDialog.getOpenFileName(self, "Background picture", last_folder(), IMAGE_FILTER)
            if p:
                b.image_path = p
            return bool(b.image_path)
        if b.mode == "video":
            p, _ = QFileDialog.getOpenFileName(self, "Background video", last_folder(), VIDEO_FILTER)
            if p:
                b.video_path = p
            return bool(b.video_path)
        return True

    def _browse(self) -> None:
        ext = FORMATS[self.format()].ext
        p, _ = QFileDialog.getSaveFileName(self, "Save as", self.path.text(), f"*{ext}")
        if p:
            self.path.setText(str(Path(p).with_suffix(ext)))

    def _other(self) -> None:
        self.more = True
        self.reject()

    def _accept(self) -> None:
        path = Path(self.path.text().strip())
        if not path.name or not path.parent.is_dir():
            QMessageBox.warning(self, "Remove background", f"Can't save to {path}: that folder doesn't exist.")
            return
        if self.purpose() == "share" and self.bg.mode in ("image", "video") and not self._pick_bg():
            return
        self.apply()
        self.accept()

    def apply(self) -> None:
        """Put the chosen background on the project and remember the choice."""
        if self.purpose() == "share":
            chosen = self.bg
        else:
            chosen = replace(self.project.background, mode="transparent")
        for k, v in vars(chosen).items():
            setattr(self.project.background, k, v)
        settings().setValue("save_purpose", self.purpose())

    def result_args(self) -> tuple[str, str]:
        return self.path.text().strip(), self.format()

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

from ..composite import BackgroundSettings
from ..fileio import unique_path  # noqa: F401 (also used by tests)
from ..project import Project
from ..video.writer import FORMATS, available_formats

VIDEO_EXTS = (".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm")
VIDEO_FILTER = "Video (*.mov *.mp4 *.m4v *.mkv *.avi *.webm);;All files (*)"
MEDIA_FILTER = ("Videos and photos (*.mov *.mp4 *.m4v *.mkv *.avi *.webm *.jpg *.jpeg *.png *.webp *.heic "
                "*.heif *.tif *.tiff *.bmp);;All files (*)")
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
    from ..video.image import PHOTO_EXTS

    return (p / "project.json").is_file() or (p.is_file() and p.suffix.lower() in VIDEO_EXTS + PHOTO_EXTS)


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


class WelcomePage(QWidget):
    """What BBG shows before a video is open: one obvious thing to do."""

    open_clicked = Signal()
    continue_clicked = Signal(str)
    folder_clicked = Signal()

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addStretch(2)
        title = QLabel("Remove the background from a video or photo")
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
        hint = QLabel("Drag a video or photo here")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("font-size: 20px; color: #6b7480")
        dl.addWidget(hint)
        dl.addSpacing(8)
        orl = QLabel("or")
        orl.setAlignment(Qt.AlignCenter)
        orl.setStyleSheet("color: #6b7480")
        dl.addWidget(orl)
        dl.addSpacing(8)
        self.open_button = QPushButton("Choose a video or photo…")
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

        self.folder_button = QPushButton("Or remove the background from every video in a folder")
        self.folder_button.setFlat(True)
        self.folder_button.setStyleSheet("color: #2f6fde; font-size: 14px")
        self.folder_button.clicked.connect(self.folder_clicked)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.folder_button)
        row.addStretch(1)
        lay.addLayout(row)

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
    ("gif", "As a GIF",
     "A short looping animation for chats and websites: no sound, small and lower quality, "
     "best under 10 seconds. See-through where the background was.", ("gif",)),
]
# Remove mode: what each choice means when the picked objects go and the rest stays.
REMOVE_TEXTS = {
    "share": "An MP4 that plays on any phone, computer or website. Where the removed objects were becomes:",
    "edit": "The video with a see-through hole where the removed objects were, for Final Cut Pro, "
            "Premiere Pro, DaVinci Resolve and the like (ProRes 4444 .mov; the files are large).",
    "web": "A WebM video with a see-through hole where the removed objects were.",
    "gif": "A short looping animation for chats and websites: no sound, small and lower quality, best "
           "under 10 seconds. See-through where the removed objects were.",
}
ERASE_CHOICE = ("erase", "Erased: filled in from the rest of the video")
SIZES = [(None, "Best quality"), (100, "Under 100 MB"), (25, "Under 25 MB (WhatsApp, email)"),
         (10, "Under 10 MB")]


def _note_row(text: str, width: int) -> QHBoxLayout:
    """An explanation under a choice, indented. The indent is layout spacing, not a
    margin inside the label, so the label's wrapped height is right and nothing is cut off."""
    row = QHBoxLayout()
    row.addSpacing(24)
    note = QLabel(text)
    note.setWordWrap(True)
    note.setFixedWidth(width - 24)
    note.setStyleSheet("color: #6b7480")
    row.addWidget(note)
    row.addStretch(1)
    return row


def format_ext(fmt: str) -> str:
    return ".gif" if fmt == "gif" else FORMATS[fmt].ext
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
        self.remove = project.mode == "remove"
        self.choices = SHARE_BACKGROUNDS
        if self.remove:
            self.choices = [ERASE_CHOICE, ("blur", "Blurred, to hide them (faces, number plates)")] + \
                [c for c in SHARE_BACKGROUNDS if c[0] != "blur"]
        self.bg = replace(project.background)
        if self.bg.mode not in dict(self.choices):
            self.bg.mode = "erase" if self.remove else "blur"
        have = {f.key for f in available_formats()} | {"gif"}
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
        for k, t in self.choices:
            self.bg_combo.addItem(t, k)
        self.bg_combo.setCurrentIndex([k for k, _ in self.choices].index(self.bg.mode))
        self.bg_combo.activated.connect(self._bg_chosen)
        self.bg_label = QLabel()
        self.bg_label.setStyleSheet("color: #6b7480")
        remembered = settings().value("save_purpose", "share")
        for i, (key, title, text, _fmt) in enumerate(self.purposes):
            if self.remove:
                text = REMOVE_TEXTS.get(key, text)
            rb = QRadioButton(title)
            rb.setStyleSheet("font-weight: bold")
            self.group.addButton(rb, i)
            self.radios[key] = rb
            lay.addWidget(rb)
            lay.addLayout(_note_row(text, 500))
            if key == "share":
                row = QHBoxLayout()
                row.setContentsMargins(24, 0, 0, 0)
                row.addWidget(self.bg_combo, 1)
                row.addWidget(self.bg_label, 1)
                lay.addLayout(row)
            lay.addSpacing(6)

        # Shape and size, for sharing (and the shape for GIFs).
        from ..reframe import SHAPES

        row = QHBoxLayout()
        self.shape_label = QLabel("Shape")
        row.addWidget(self.shape_label)
        self.shape = QComboBox()
        self.shape.addItem("Same as the video", None)
        for key, (_w, _h, name) in SHAPES.items():
            self.shape.addItem(name, key)
        self.shape.setToolTip("A crop that follows what you kept, for phones and social media")
        row.addWidget(self.shape, 1)
        self.size_label = QLabel("Size")
        row.addWidget(self.size_label)
        self.size = QComboBox()
        for mb, name in SIZES:
            self.size.addItem(name, mb)
        row.addWidget(self.size, 1)
        lay.addLayout(row)
        self.shape.setCurrentIndex(max(0, self.shape.findData(settings().value("save_shape", None))))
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
        self.ok = buttons.addButton("Remove objects" if self.remove else "Remove background",
                                    QDialogButtonBox.AcceptRole)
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
        self._base = stem.with_name(f"{stem.stem} ({'objects removed' if self.remove else 'no background'})")
        self.group.idToggled.connect(lambda _i, on: on and self._update())
        self._update()

    # -- state --------------------------------------------------------------

    def purpose(self) -> str:
        return self.purposes[max(0, self.group.checkedId())][0]

    def format(self) -> str:
        return self.purposes[max(0, self.group.checkedId())][3]

    def _update(self) -> None:
        ext = format_ext(self.format())
        cur = self.path.text().strip()
        if cur:
            p = Path(cur)
            self.path.setText(str(p.with_suffix(ext)))
        else:
            self.path.setText(str(unique_path(self._base.with_suffix(ext))))
        share = self.purpose() == "share"
        self.bg_combo.setEnabled(share)
        self.bg_label.setEnabled(share)
        if hasattr(self, "shape"):
            for w in (self.shape, self.shape_label):
                w.setEnabled(self.purpose() in ("share", "gif"))
            for w in (self.size, self.size_label):
                w.setEnabled(share)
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
        ext = format_ext(self.format())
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
        settings().setValue("save_shape", self.shape.currentData())

    def result_args(self) -> tuple[str, str]:
        return self.path.text().strip(), self.format()

    def options(self) -> dict:
        """Shape and size for saving: {"shape": "9:16" | None, "max_mb": 25 | None}."""
        purpose = self.purpose()
        return {"shape": self.shape.currentData() if purpose in ("share", "gif") else None,
                "max_mb": self.size.currentData() if purpose == "share" else None}


def quick_frames(path: str | Path) -> int:
    """A video's frame count from its header (no scan); 0 if unreadable."""
    import av

    try:
        with av.open(str(path)) as c:
            v = c.streams.video[0]
            if v.frames:
                return int(v.frames)
            seconds = float(c.duration / 1e6) if c.duration else float(v.duration * v.time_base or 0)
            return int(seconds * float(v.average_rate or 30))
    except Exception:
        return 0


class BatchDialog(QDialog):
    """Remove the background from every video in a folder: which folder,
    what to keep, what the videos are for, where the results go."""

    def __init__(self, parent, folder: str = "", estimator=None):
        super().__init__(parent)
        self.setWindowTitle("Remove the background from a folder")
        self.estimator = estimator  # (videos, phrases) -> text
        self.bg = BackgroundSettings("blur")
        lay = QVBoxLayout(self)
        lay.setSizeConstraint(QLayout.SetFixedSize)

        lay.addWidget(self._heading("Which folder?"))
        row = QHBoxLayout()
        self.folder = QLineEdit(folder)
        self.folder.textChanged.connect(self._update)
        row.addWidget(self.folder, 1)
        b = QPushButton("Choose…")
        b.clicked.connect(self._choose_folder)
        row.addWidget(b)
        lay.addLayout(row)
        self.count = QLabel()
        self.count.setStyleSheet("color: #6b7480")
        lay.addWidget(self.count)

        row = QHBoxLayout()
        row.addWidget(self._heading("What do you want to"))
        self.keep_it = QRadioButton("keep?")
        self.remove_it = QRadioButton("remove?")
        self.keep_it.setChecked(True)
        for rb in (self.keep_it, self.remove_it):
            rb.setStyleSheet("font-weight: bold; margin-top: 6px")
            row.addWidget(rb)
        row.addStretch(1)
        self.remove_it.toggled.connect(self._mode_changed)
        lay.addLayout(row)
        self.keep = QLineEdit()
        self.keep.setPlaceholderText("Type it: person, dog… (commas between several)")
        self.keep.textChanged.connect(self._update)
        lay.addWidget(self.keep)

        lay.addWidget(self._heading("What are the videos for?"))
        have = {f.key for f in available_formats()}
        self.purpose = QComboBox()
        for key, title, _text, fmts in PURPOSES:
            fmt = next((f for f in fmts if f in have), None)
            if fmt:
                self.purpose.addItem(title, fmt)
        self.purpose.currentIndexChanged.connect(self._update)
        lay.addWidget(self.purpose)
        row = QHBoxLayout()
        self.bg_label = QLabel("Background:")
        row.addWidget(self.bg_label)
        self.bg_combo = QComboBox()
        self._fill_bg_choices()
        self.bg_combo.activated.connect(self._bg_chosen)
        row.addWidget(self.bg_combo, 1)
        lay.addLayout(row)

        lay.addWidget(self._heading("Where should the results go?"))
        self.next_to = QRadioButton("Next to each video")
        self.next_to.setChecked(True)
        self.elsewhere = QRadioButton("In this folder:")
        row = QHBoxLayout()
        row.addWidget(self.elsewhere)
        self.out = QLineEdit()
        self.out.textChanged.connect(lambda: self.elsewhere.setChecked(True))
        row.addWidget(self.out, 1)
        b = QPushButton("Choose…")
        b.clicked.connect(self._choose_out)
        row.addWidget(b)
        lay.addWidget(self.next_to)
        lay.addLayout(row)

        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setFixedWidth(520)
        self.note.setStyleSheet("color: #6b7480")
        lay.addWidget(self.note)
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Start", QDialogButtonBox.AcceptRole)
        self.ok.setStyleSheet(PRIMARY_STYLE.replace("padding: 8px 18px", "padding: 5px 16px"))
        buttons.addButton(QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self._update()

    def mode(self) -> str:
        return "remove" if self.remove_it.isChecked() else "keep"

    def _fill_bg_choices(self) -> None:
        self.bg_combo.clear()
        if self.mode() == "remove":
            choices = [ERASE_CHOICE, ("blur", "Blurred, to hide them (faces, number plates)"),
                       ("colour", "A colour…"), ("image", "A picture…")]
        else:
            choices = [c for c in SHARE_BACKGROUNDS if c[0] != "video"]
        for k, t in choices:
            self.bg_combo.addItem(t, k)
        self.bg.mode = choices[0][0]

    def _mode_changed(self) -> None:
        self.setWindowTitle("Remove objects from a folder" if self.mode() == "remove"
                            else "Remove the background from a folder")
        self.bg_label.setText("Where they were:" if self.mode() == "remove" else "Background:")
        self._fill_bg_choices()
        self._update()

    @staticmethod
    def _heading(text: str) -> QLabel:
        label = QLabel(text)
        label.setStyleSheet("font-weight: bold; margin-top: 6px")
        return label

    def videos(self) -> list[Path]:
        from ..batch import videos_in

        folder = Path(self.folder.text().strip())
        return videos_in(folder) if folder.is_dir() else []

    def phrases(self) -> list[str]:
        return [p.strip() for p in self.keep.text().split(",") if p.strip()]

    def format(self) -> str:
        return self.purpose.currentData()

    def _update(self) -> None:
        videos = self.videos()
        self.count.setText(f"{len(videos)} video{'s' if len(videos) != 1 else ''} found"
                           if self.folder.text().strip() else "")
        share = self.format() != "gif" and not FORMATS[self.format()].alpha
        self.bg_label.setVisible(share)
        self.bg_combo.setVisible(share)
        text = self.estimator(videos, self.phrases()) if (self.estimator and videos and self.phrases()) else ""
        self.note.setText(text)
        self.note.setVisible(bool(text))
        self.ok.setEnabled(bool(videos and self.phrases()))

    def _choose_folder(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Folder of videos", self.folder.text() or last_folder())
        if d:
            self.folder.setText(d)

    def _choose_out(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Put the results in", self.out.text() or self.folder.text())
        if d:
            self.out.setText(d)

    def _bg_chosen(self) -> None:
        self.bg.mode = self.bg_combo.currentData()
        if self.bg.mode == "colour":
            c = QColorDialog.getColor(QColor(*self.bg.colour), self, "Background colour")
            if c.isValid():
                self.bg.colour = (c.red(), c.green(), c.blue())
        elif self.bg.mode == "image":
            p, _ = QFileDialog.getOpenFileName(self, "Background picture", last_folder(), IMAGE_FILTER)
            if p:
                self.bg.image_path = p
            elif not self.bg.image_path:
                self.bg.mode = "blur"
                self.bg_combo.setCurrentIndex(0)

    def _accept(self) -> None:
        if self.elsewhere.isChecked() and not Path(self.out.text().strip()).is_dir():
            QMessageBox.warning(self, "Remove background", "Choose the folder for the results.")
            return
        remember_folder(self.folder.text().strip())
        self.accept()

    def result_args(self):
        """(videos, phrases, format, background, output folder or None)."""
        see_through = self.format() == "gif" or FORMATS[self.format()].alpha
        bg = BackgroundSettings("transparent") if see_through else replace(self.bg)
        out = self.out.text().strip() if self.elsewhere.isChecked() else None
        return self.videos(), self.phrases(), self.format(), bg, out


class PhotoSaveDialog(QDialog):
    """Save a photo: a see-through PNG, or a JPEG on a new background."""

    def __init__(self, parent, project: Project):
        super().__init__(parent)
        self.setWindowTitle("Remove background")
        self.project = project
        self.more = False
        self.remove = project.mode == "remove"
        self.bg = replace(project.background)
        allowed = ("erase", "blur", "colour", "image") if self.remove else ("blur", "colour", "image")
        if self.bg.mode not in allowed:
            if self.remove:
                self.bg.mode = "erase"
            else:
                self.bg.mode = "colour"
                self.bg.colour = (255, 255, 255)
        lay = QVBoxLayout(self)
        lay.setSizeConstraint(QLayout.SetFixedSize)
        q = QLabel("How do you want the photo?")
        q.setStyleSheet("font-size: 15px; font-weight: bold")
        lay.addWidget(q)
        self.png = QRadioButton("See-through (PNG)")
        self.jpg = QRadioButton("On a new background (JPEG)")
        png_text = ("For editing, slides, documents and websites: a see-through hole where the removed "
                    "objects were." if self.remove else
                    "For editing, slides, documents and websites: everything but what you kept is transparent.")
        jpg_text = ("To share or print. Where the removed objects were becomes:" if self.remove else
                    "To share or print. The background becomes:")
        for rb, text in ((self.png, png_text), (self.jpg, jpg_text)):
            rb.setStyleSheet("font-weight: bold")
            lay.addWidget(rb)
            lay.addLayout(_note_row(text, 480))
        row = QHBoxLayout()
        row.setContentsMargins(24, 0, 0, 0)
        self.bg_combo = QComboBox()
        options = [("colour", "A colour… (white to start with)"), ("blur", "The original background, blurred"),
                   ("image", "A picture…")]
        if self.remove:
            options = [("erase", "Erased: painted in from around it"), ("blur", "Blurred (to hide it)"),
                       ("colour", "A colour…"), ("image", "A picture…")]
        for k, t in options:
            self.bg_combo.addItem(t, k)
        self.bg_combo.setCurrentIndex([k for k, _ in options].index(self.bg.mode))
        self.bg_combo.activated.connect(self._bg_chosen)
        row.addWidget(self.bg_combo, 1)
        lay.addLayout(row)
        (self.jpg if settings().value("photo_format", "png") == "jpg" else self.png).setChecked(True)

        row = QHBoxLayout()
        row.addWidget(QLabel("Save as"))
        self.path = QLineEdit()
        row.addWidget(self.path, 1)
        change = QPushButton("Change…")
        change.clicked.connect(self._browse)
        row.addWidget(change)
        lay.addLayout(row)
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton("Save", QDialogButtonBox.AcceptRole)
        self.ok.setStyleSheet(PRIMARY_STYLE.replace("padding: 8px 18px", "padding: 5px 16px"))
        self.ok.setDefault(True)
        buttons.addButton(QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        src = Path(project.video_path)
        self._base = src.with_name(f"{src.stem} ({'objects removed' if self.remove else 'no background'})")
        self.png.toggled.connect(self._update)
        self._update()

    def format(self) -> str:
        return "png" if self.png.isChecked() else "jpg"

    def _update(self) -> None:
        ext = ".png" if self.format() == "png" else ".jpg"
        cur = self.path.text().strip()
        self.path.setText(str(Path(cur).with_suffix(ext)) if cur else str(unique_path(self._base.with_suffix(ext))))
        self.bg_combo.setEnabled(self.format() == "jpg")

    def _bg_chosen(self) -> None:
        self.bg.mode = self.bg_combo.currentData()
        if self.bg.mode == "colour":
            c = QColorDialog.getColor(QColor(*self.bg.colour), self, "Background colour")
            if c.isValid():
                self.bg.colour = (c.red(), c.green(), c.blue())
        elif self.bg.mode == "image":
            p, _ = QFileDialog.getOpenFileName(self, "Background picture", last_folder(), IMAGE_FILTER)
            if p:
                self.bg.image_path = p

    def _browse(self) -> None:
        ext = ".png" if self.format() == "png" else ".jpg"
        p, _ = QFileDialog.getSaveFileName(self, "Save as", self.path.text(), f"*{ext}")
        if p:
            self.path.setText(str(Path(p).with_suffix(ext)))

    def _accept(self) -> None:
        path = Path(self.path.text().strip())
        if not path.name or not path.parent.is_dir():
            QMessageBox.warning(self, "Remove background", f"Can't save to {path}: that folder doesn't exist.")
            return
        if self.format() == "jpg" and self.bg.mode == "image" and not self.bg.image_path:
            QMessageBox.warning(self, "Remove background", "Choose the picture for the background.")
            return
        self.apply()
        self.accept()

    def apply(self) -> None:
        chosen = self.bg if self.format() == "jpg" else replace(self.project.background, mode="transparent")
        for k, v in vars(chosen).items():
            setattr(self.project.background, k, v)
        settings().setValue("photo_format", self.format())

    def result_args(self) -> tuple[str, str]:
        return self.path.text().strip(), self.format()
